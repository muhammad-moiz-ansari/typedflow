import json

from typedflow.experiments import prompt_budget as pb

PROFILES = {
    "big": {"model": "m-big", "num_ctx": 8192, "max_output_tokens": 1500},
    "small": {"model": "m-small", "num_ctx": 4096, "max_output_tokens": 1500},
}


def rows(*chars, representation="tfsm"):
    return [{"domain": "crm", "task": f"t{i}", "representation": representation, "chars": c}
            for i, c in enumerate(chars)]


def test_room_reserves_the_output_cap():
    assert pb.room(PROFILES["big"]) == 6692
    assert pb.room(PROFILES["small"]) == 2596


def test_summary_flags_only_prompts_that_do_not_fit():
    result = pb.summarize(rows(3000, 9000, 30000), PROFILES, chars_per_token=3.0)
    small = result["profiles"]["small"]["representations"]["tfsm"]
    big = result["profiles"]["big"]["representations"]["tfsm"]
    assert small["over_budget_tasks"] == ["t1", "t2"] and not small["fits_all"]
    assert big["over_budget_tasks"] == ["t2"]
    assert small["max_tokens"] == 10000 and small["headroom_at_max"] == 2596 - 10000


def test_all_fit_when_prompts_are_short():
    result = pb.summarize(rows(300, 600), PROFILES, chars_per_token=3.0)
    assert all(e["representations"]["tfsm"]["fits_all"] for e in result["profiles"].values())


def test_real_dev_prompts_are_built_for_every_task_and_representation():
    sizes = pb.prompt_sizes("dev")
    assert len(sizes) == 3 * 5 * 2  # 3 domains x 5 dev tasks x 2 representations
    assert all(r["chars"] > 500 for r in sizes)


def test_cli_exit_code_reports_overflow(tmp_path, capsys):
    config = tmp_path / "models.json"
    config.write_text(json.dumps({"models": PROFILES}))
    code = pb.main(["--models", str(config), "--split", "dev", "--json"])
    assert code == 3  # the small profile cannot hold the real generation prompts
    assert json.loads(capsys.readouterr().out)["profiles"]["small"]["representations"]["tfsm"]["over_budget"] > 0
