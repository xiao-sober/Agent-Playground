from agent_playground import Agent, FakeModelAdapter, ReviewTeam


def test_review_team_runs_generator_before_reviewer_and_skips_refiner_on_pass(tmp_path):
    generator_model = FakeModelAdapter("initial answer")
    reviewer_model = FakeModelAdapter(
        '{"status": "pass", "issues": [], "suggestions": [], "reason": "ok"}'
    )
    refiner_model = FakeModelAdapter("refined answer")
    team = ReviewTeam(
        generator=Agent("generator", generator_model, trace_dir=None),
        reviewer=Agent("reviewer", reviewer_model, trace_dir=None),
        refiner=Agent("refiner", refiner_model, trace_dir=None),
        max_rounds=3,
        trace_dir=tmp_path / "traces",
    )

    run = team.run("demo")

    assert run.status == "pass"
    assert run.stop_reason == "reviewer_passed"
    assert run.rounds == 1
    assert run.output == "initial answer"
    assert len(generator_model.requests) == 1
    assert len(reviewer_model.requests) == 1
    assert len(refiner_model.requests) == 0
    event_roles = [
        event.role
        for event in run.trace.events
        if event.type == "agent_call_completed"
    ]
    assert event_roles == ["generator", "reviewer"]


def test_review_team_refines_after_fail_and_stops_on_pass(tmp_path):
    reviewer_model = FakeModelAdapter(
        [
            '{"status": "fail", "issues": ["bad"], "suggestions": ["fix"], "reason": "needs work"}',
            '{"status": "pass", "issues": [], "suggestions": [], "reason": "ok"}',
        ]
    )
    refiner_model = FakeModelAdapter("better answer")
    team = ReviewTeam(
        generator=Agent("generator", FakeModelAdapter("bad answer"), trace_dir=None),
        reviewer=Agent("reviewer", reviewer_model, trace_dir=None),
        refiner=Agent("refiner", refiner_model, trace_dir=None),
        max_rounds=3,
        trace_dir=tmp_path / "traces",
    )

    run = team.run("demo")

    assert run.status == "pass"
    assert run.stop_reason == "reviewer_passed"
    assert run.rounds == 2
    assert run.output == "better answer"
    assert len(refiner_model.requests) == 1
    assert [item["status"] for item in run.review_history] == ["fail", "pass"]
    completed_roles = {
        event.role
        for event in run.trace.events
        if event.type == "agent_call_completed"
    }
    assert completed_roles == {"generator", "reviewer", "refiner"}
    assert [call.role for call in run.trace.model_calls] == [
        "generator",
        "reviewer",
        "refiner",
        "reviewer",
    ]
    review_rounds = [
        event.round
        for event in run.trace.events
        if event.type == "review_completed"
    ]
    assert review_rounds == [1, 2]


def test_review_team_stops_when_max_rounds_is_reached(tmp_path):
    reviewer_model = FakeModelAdapter(
        [
            '{"status": "fail", "issues": ["bad"], "suggestions": ["fix"], "reason": "first"}',
            '{"status": "fail", "issues": ["still bad"], "suggestions": ["fix again"], "reason": "second"}',
        ]
    )
    refiner_model = FakeModelAdapter("better answer")
    team = ReviewTeam(
        generator=Agent("generator", FakeModelAdapter("bad answer"), trace_dir=None),
        reviewer=Agent("reviewer", reviewer_model, trace_dir=None),
        refiner=Agent("refiner", refiner_model, trace_dir=None),
        max_rounds=2,
        trace_dir=tmp_path / "traces",
    )

    run = team.run("demo")

    assert run.status == "fail"
    assert run.stop_reason == "max_rounds_reached"
    assert run.rounds == 2
    assert len(refiner_model.requests) == 1
    assert [item["round"] for item in run.review_history] == [1, 2]


def test_review_team_handles_invalid_reviewer_json(tmp_path):
    team = ReviewTeam(
        generator=Agent("generator", FakeModelAdapter("answer"), trace_dir=None),
        reviewer=Agent("reviewer", FakeModelAdapter("not json"), trace_dir=None),
        refiner=Agent("refiner", FakeModelAdapter("refined"), trace_dir=None),
        max_rounds=1,
        trace_dir=tmp_path / "traces",
    )

    run = team.run("demo")

    assert run.status == "fail"
    assert run.review_history[0]["parse_error"] is not None
    assert run.review_history[0]["raw_output"] == "not json"
    assert run.trace.errors
    assert run.trace_path.exists()


def test_review_team_handles_invalid_reviewer_schema(tmp_path):
    team = ReviewTeam(
        generator=Agent("generator", FakeModelAdapter("answer"), trace_dir=None),
        reviewer=Agent(
            "reviewer",
            FakeModelAdapter('{"status": "pass", "issues": "not-a-list"}'),
            trace_dir=None,
        ),
        refiner=Agent("refiner", FakeModelAdapter("refined"), trace_dir=None),
        max_rounds=1,
        trace_dir=tmp_path / "traces",
    )

    run = team.run("demo")

    assert run.status == "fail"
    assert run.review_history[0]["parse_error"] is not None
    assert "must be a list" in run.review_history[0]["parse_error"]


def test_review_team_trace_timeline_is_readable(tmp_path):
    team = ReviewTeam(
        generator=Agent("generator", FakeModelAdapter("answer"), trace_dir=None),
        reviewer=Agent(
            "reviewer",
            FakeModelAdapter('{"status": "pass", "issues": [], "suggestions": [], "reason": "ok"}'),
            trace_dir=None,
        ),
        refiner=Agent("refiner", FakeModelAdapter("refined"), trace_dir=None),
        trace_dir=tmp_path / "traces",
    )

    run = team.run("demo")
    timeline = run.trace.format_timeline()

    assert "[team] review-team started" in timeline
    assert "[round 1] Reviewer returned pass" in timeline
    assert "[team] ReviewTeam completed: pass" in timeline
