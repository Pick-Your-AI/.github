"""Offline tests for reusable Pullfrog workflows, specialist routing, and provider retries."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import yaml

SCRIPTS = Path(__file__).resolve().parents[1] / ".github" / "scripts"
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
ROUTINE_REUSABLE = WORKFLOWS / "pullfrog-routine-reusable.yml"
ROUTINE_CALLER = WORKFLOWS / "pullfrog-routine.yml"
FINAL_REUSABLE = WORKFLOWS / "pullfrog-final-reusable.yml"
FINAL_CALLER = WORKFLOWS / "pullfrog-final.yml"
RUN = {"REPO": "example/repo", "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1"}
REVISIONS = {"head_sha": "a" * 40, "base_sha": "b" * 40}

with patch.object(sys, "path", [str(SCRIPTS), *sys.path]), patch.dict(os.environ, RUN):
    import pullfrog_context as context
    import pullfrog_final as final
    import pullfrog_routine as routine


class RoutineReviewTests(unittest.TestCase):
    def binding(self, value, expected):
        # Check the step or job supplying the value, ignoring YAML line wrapping.
        self.assertTrue(value.startswith("${{") and value.endswith("}}"), value)
        self.assertEqual(value[3:-2].split(), expected.split())

    def test_workflow_keeps_questions_models_and_reports_in_their_own_slot(self):
        jobs = yaml.safe_load(ROUTINE_REUSABLE.read_text())["jobs"]
        for slot in ("a", "b"):
            first, backup = "specialist_" + slot, "fallback_" + slot
            for field in ("role_", "model_", "fallback_"):
                key = field + slot
                self.binding(
                    jobs["route"]["outputs"][key], "steps.select.outputs." + key
                )
            role = "needs.route.outputs.role_" + slot
            for job, source in ((first, "model_"), (backup, "fallback_")):
                env = jobs[job]["env"]
                self.binding(env["REVIEW_LANE"], role)
                self.binding(
                    env["REVIEW_MODEL"], "needs.route.outputs." + source + slot
                )
            reports = [
                f"needs.{job}.result == 'success' && needs.{job}.outputs.report"
                for job in (first, backup)
            ]
            for lead in ("review", "fallback_lead"):
                env = jobs[lead]["env"]
                self.binding(env["SPECIALIST_" + slot.upper()], role)
                self.assertTrue({first, backup}.issubset(jobs[lead]["needs"]))
                self.binding(
                    env["REPORT_" + slot.upper()], " || ".join([*reports, "''"])
                )

    def test_workflow_retries_only_on_request_and_publishes_the_selected_lead(self):
        workflow = yaml.safe_load(ROUTINE_REUSABLE.read_text())
        jobs = workflow["jobs"]
        self.assertEqual(workflow["env"]["REVIEW_ATTEMPT"], "primary")
        self.assertEqual(
            jobs["review"]["env"]["REVIEW_MODEL"], routine.ROLES["lead"][0]
        )
        self.assertEqual(
            jobs["fallback_lead"]["env"]["REVIEW_MODEL"], routine.FALLBACKS["lead"][0]
        )
        for first, retry in (
            ("specialist_a", "fallback_a"),
            ("specialist_b", "fallback_b"),
            ("review", "fallback_lead"),
        ):
            self.assertIn(first, jobs[retry]["needs"])
            self.assertEqual(jobs[retry]["env"]["REVIEW_ATTEMPT"], "fallback")
            self.assertCountEqual(
                " ".join(jobs[retry]["if"].split()).split(" && "),
                [
                    "!cancelled()",
                    f"needs.{first}.result == 'success'",
                    f"needs.{first}.outputs.retry == 'true'",
                ],
            )
            self.binding(jobs[first]["outputs"]["retry"], "steps.verify.outputs.retry")
            # A retry must use the same restricted tools and verify its own result.
            self.assertEqual(jobs[first]["steps"], jobs[retry]["steps"])
            permissions = jobs[first]["permissions"]
            self.assertEqual(permissions, jobs[retry]["permissions"])
            self.assertEqual(
                {k for k, v in permissions.items() if v == "write"}, {"id-token"}
            )
            for job in (first, retry):
                self.binding(
                    jobs[job]["outputs"]["report"], "steps.verify.outputs.report"
                )
            steps = {s["id"]: s for s in jobs[first]["steps"] if "id" in s}
            agent = steps["agent"]
            self.binding(agent["with"]["model"], "env.REVIEW_MODEL")
            self.binding(agent["continue-on-error"], "env.REVIEW_ATTEMPT == 'primary'")
            # The conclusion can be success after continue-on-error masks a failure.
            verify = steps["verify"]["env"]
            self.binding(verify["AGENT_OUTCOME"], "steps.agent.outcome")
            self.binding(verify["RAW_RESULT"], "steps.agent.outputs.result")
        publish = jobs["publish"]
        self.assertIn("fallback_lead", publish["needs"])
        self.assertIn(
            "(needs.review.outputs.retry != 'true' || needs.fallback_lead.result == 'success')",
            " ".join(publish["if"].split()),
        )
        env = publish["steps"][-1]["env"]
        self.binding(
            env["REVIEW_RESULT"],
            "needs.review.outputs.report || needs.fallback_lead.outputs.report",
        )
        self.binding(
            env["REVIEW_ATTEMPT"],
            "needs.review.outputs.retry == 'true' && 'fallback' || 'primary'",
        )

    def test_tests_specialist_in_either_slot_and_manual_dispatch(self):
        for requested, files, slot in (
            ("automatic", ["tests/test_index.py"], "a"),
            ("automatic", ["api/schema.py", "tests/test_index.py"], "b"),
            ("tests", ["example.py"], "a"),
        ):
            diff = "".join(f"diff --git a/{path} b/{path}\n+value\n" for path in files)
            packet = dict(REVISIONS, files=files, diff=diff, diff_parts=[])
            outputs = {}
            with (
                self.subTest(requested=requested, files=files),
                patch.dict(os.environ, {"REQUESTED_SPECIALISTS": requested}),
                patch.object(routine, "snapshot", return_value=packet),
                patch.object(final, "packet_digest", return_value="digest"),
                patch.object(routine, "output", side_effect=outputs.__setitem__),
            ):
                routine.route()
                self.assertEqual(outputs["role_" + slot], "tests")
                self.assertEqual(outputs["model_" + slot], "anthropic/claude-sonnet")
                self.assertEqual(outputs["fallback_" + slot], "deepseek/deepseek-flash")
        pattern = routine.ROLES["tests"][1]
        self.assertRegex("anthropic/claude-sonnet-5-5", f"^{pattern}$")
        self.assertNotRegex("openai-compatible/ollama-cloud", f"^{pattern}$")

    def prepare_lead(self, **slots):
        env = dict(slots, REVIEW_LANE="lead", REVIEW_MODEL=routine.ROLES["lead"][0])
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, env, clear=True),
            patch.object(routine, "CONTEXT", Path(folder) / "context.json"),
            patch.object(final, "load_packet", return_value=REVISIONS),
            patch.object(routine.subprocess, "run"),
            patch.object(final, "stage_evidence") as stage,
            redirect_stdout(io.StringIO()),
        ):
            routine.prepare()
            return (Path(folder) / "task.txt").read_text(), stage.call_args.args[1]

    def test_lead_covers_missing_questions_and_keeps_verified_reports(self):
        contracts = dict(
            REVISIONS, role="contracts", focus_id=context.focus_digest(""), findings=[]
        )
        task, reports = self.prepare_lead(
            SPECIALIST_A="contracts",
            REPORT_A=json.dumps(contracts),
            SPECIALIST_B="tests",
            REPORT_B="",
        )
        self.assertEqual(reports, [contracts])
        self.assertIn(routine.ROLES["tests"][2], task)
        self.assertNotIn(routine.ROLES["contracts"][2], task)

    def test_lead_covers_only_selected_roles_when_no_reports_arrive(self):
        for roles in (("contracts", "tests"), ("tests", ""), ("", "")):
            with self.subTest(roles=roles):
                task, reports = self.prepare_lead(
                    SPECIALIST_A=roles[0], SPECIALIST_B=roles[1]
                )
                self.assertIsNone(reports)
                for role in ("contracts", "tests"):
                    self.assertEqual(routine.ROLES[role][2] in task, role in roles)

    def test_mismatched_report_is_rejected(self):
        report = dict(
            REVISIONS, role="contracts", focus_id=context.focus_digest(""), findings=[]
        )
        with self.assertRaises(ValueError):
            self.prepare_lead(SPECIALIST_A="tests", REPORT_A=json.dumps(report))

    def test_prepare_exits_78_on_stale_snapshot_and_sets_ready_on_success(self):
        err = routine.subprocess.CalledProcessError(78, ["pullfrog_context.py"])
        outputs = {}
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, {"REVIEW_LANE": "lead", "REVIEW_MODEL": routine.ROLES["lead"][0], "GITHUB_OUTPUT": str(Path(folder) / "out")}, clear=True),
            patch.object(routine, "CONTEXT", Path(folder) / "context.json"),
            patch.object(final, "load_packet", return_value=REVISIONS),
            patch.object(routine.subprocess, "run", side_effect=err),
            patch.object(routine, "output", side_effect=outputs.__setitem__),
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as cm:
                routine.prepare()
            self.assertEqual(cm.exception.code, 78)
            self.assertEqual(outputs, {})
        outputs.clear()
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, {"REVIEW_LANE": "lead", "REVIEW_MODEL": routine.ROLES["lead"][0], "GITHUB_OUTPUT": str(Path(folder) / "out")}, clear=True),
            patch.object(routine, "CONTEXT", Path(folder) / "context.json"),
            patch.object(final, "load_packet", return_value=REVISIONS),
            patch.object(routine.subprocess, "run"),
            patch.object(final, "stage_evidence"),
            patch.object(routine, "output", side_effect=outputs.__setitem__),
            redirect_stdout(io.StringIO()),
        ):
            routine.prepare()
            self.assertEqual(outputs, {"ready": "true"})

    def test_reusable_workflow_handles_prepare_exit_78_cleanly(self):
        workflow = yaml.safe_load(ROUTINE_REUSABLE.read_text())
        jobs = workflow["jobs"]
        steps = {s["name"]: s for s in jobs["specialist_a"]["steps"]}
        prep = steps["Prepare a data-only review packet"]
        self.assertEqual(prep["id"], "prepare")
        self.assertIn('if [ "$code" = 78 ]; then exit 0; fi', prep["run"])
        self.assertEqual(steps["Review changed behavior"]["if"], "steps.prepare.outputs.ready == 'true'")
        self.assertEqual(steps["Verify the guarded report or request a provider retry"]["if"], "steps.prepare.outputs.ready == 'true'")
        pub_if = " ".join(jobs["publish"]["if"].split())
        self.assertIn("(needs.review.outputs.report != '' || needs.fallback_lead.outputs.report != '')", pub_if)
        report.update(role="tests", head_sha="c" * 40)
        with self.assertRaises(ValueError):
            self.prepare_lead(SPECIALIST_A="tests", REPORT_A=json.dumps(report))

    def test_prepare_exits_78_on_stale_snapshot_and_sets_ready_on_success(self):
        err = routine.subprocess.CalledProcessError(78, ["pullfrog_context.py"])
        outputs = {}
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, {"REVIEW_LANE": "lead", "REVIEW_MODEL": routine.ROLES["lead"][0], "GITHUB_OUTPUT": str(Path(folder) / "out")}, clear=True),
            patch.object(routine, "CONTEXT", Path(folder) / "context.json"),
            patch.object(final, "load_packet", return_value=REVISIONS),
            patch.object(routine.subprocess, "run", side_effect=err),
            patch.object(routine, "output", side_effect=outputs.__setitem__),
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as cm:
                routine.prepare()
            self.assertEqual(cm.exception.code, 78)
            self.assertEqual(outputs, {})
        outputs.clear()
        with (
            TemporaryDirectory() as folder,
            patch.dict(os.environ, {"REVIEW_LANE": "lead", "REVIEW_MODEL": routine.ROLES["lead"][0], "GITHUB_OUTPUT": str(Path(folder) / "out")}, clear=True),
            patch.object(routine, "CONTEXT", Path(folder) / "context.json"),
            patch.object(final, "load_packet", return_value=REVISIONS),
            patch.object(routine.subprocess, "run"),
            patch.object(final, "stage_evidence"),
            patch.object(routine, "output", side_effect=outputs.__setitem__),
            redirect_stdout(io.StringIO()),
        ):
            routine.prepare()
            self.assertEqual(outputs, {"ready": "true"})

    def test_reusable_workflow_handles_prepare_exit_78_cleanly(self):
        workflow = yaml.safe_load(ROUTINE_REUSABLE.read_text())
        jobs = workflow["jobs"]
        steps = {s["name"]: s for s in jobs["specialist_a"]["steps"]}
        prep = steps["Prepare a data-only review packet"]
        self.assertEqual(prep["id"], "prepare")
        self.assertIn('if [ "$code" = 78 ]; then exit 0; fi', prep["run"])
        self.assertEqual(steps["Review changed behavior"]["if"], "steps.prepare.outputs.ready == 'true'")
        self.assertEqual(steps["Verify the guarded report or request a provider retry"]["if"], "steps.prepare.outputs.ready == 'true'")
        pub_if = " ".join(jobs["publish"]["if"].split())
        self.assertIn("(needs.review.outputs.report != '' || needs.fallback_lead.outputs.report != '')", pub_if)


class ProviderRetryTests(unittest.TestCase):
    def test_each_role_changes_provider_once(self):
        for role, (model, _, _) in routine.ROLES.items():
            with (
                self.subTest(role=role),
                patch.dict(os.environ, REVIEW_ATTEMPT="fallback"),
            ):
                backup, _ = routine.review_model(role)
                self.assertNotEqual(model.split("/")[0], backup.split("/")[0])
                self.assertIn(
                    backup, {"deepseek/deepseek-flash", "anthropic/claude-sonnet"}
                )
        with (
            patch.dict(os.environ, REVIEW_ATTEMPT="third"),
            self.assertRaises(ValueError),
        ):
            routine.review_model("tests")

    def test_only_an_empty_failed_first_call_requests_a_retry(self):
        for lane in ("tests", "lead"):
            env = {
                "REVIEW_LANE": lane,
                "REVIEW_ATTEMPT": "primary",
                "RAW_RESULT": "",
                "AGENT_OUTCOME": "failure",
            }
            outputs = {}
            with (
                patch.dict(os.environ, env),
                patch.object(routine, "output", side_effect=outputs.__setitem__),
                redirect_stdout(io.StringIO()),
            ):
                routine.compact()
                self.assertEqual(outputs, {"retry": "true"})
                outputs.clear()
                for changes in (
                    {"AGENT_OUTCOME": "cancelled"},
                    {"AGENT_OUTCOME": "success"},
                    {"REVIEW_ATTEMPT": "fallback"},
                    {"RAW_RESULT": '{"verdict":"complete","findings":[]}'},
                ):
                    with (
                        self.subTest(lane=lane, changes=changes),
                        patch.dict(os.environ, changes),
                        self.assertRaises(ValueError),
                    ):
                        routine.compact()
                self.assertEqual(outputs, {})

    def test_fallback_requires_a_complete_receipt_from_the_selected_provider(self):
        outputs = {}
        with (
            TemporaryDirectory() as folder,
            patch.object(final, "stage_directory", return_value=Path(folder)),
            patch.object(routine, "output", side_effect=outputs.__setitem__),
            patch.dict(
                os.environ,
                REVIEW_LANE="tests",
                REVIEW_ATTEMPT="fallback",
                AGENT_OUTCOME="success",
            ),
            redirect_stdout(io.StringIO()),
        ):
            packet = dict(REVISIONS, file_inventory=[])
            (Path(folder) / "raw-context.json").write_text(json.dumps(packet))
            for model, verdict, covered in (
                ("anthropic/claude-sonnet-5-5", "complete", 2),
                ("deepseek/deepseek-flash", "incomplete", 2),
                ("deepseek/deepseek-flash", "complete", 1),
                ("deepseek/deepseek-flash", "complete", 2),
            ):
                result = {"verdict": verdict, "findings": []}
                receipt = {
                    "model": model,
                    "tools": ["pullfrog_set_output", "read"],
                    "pages": 2,
                    "covered": covered,
                    "result": result,
                }
                (Path(folder) / "receipt.json").write_text(json.dumps(receipt))
                os.environ["RAW_RESULT"] = json.dumps(result)
                if (
                    model != "deepseek/deepseek-flash"
                    or verdict != "complete"
                    or covered != 2
                ):
                    with self.assertRaises(ValueError):
                        routine.compact()
                    self.assertEqual(outputs, {})
                else:
                    routine.compact()
                    report = json.loads(outputs["report"])
                    self.assertEqual(
                        (report["role"], report["model"]), ("tests", model)
                    )
                    self.assertNotIn("retry", outputs)

    def test_publisher_requires_the_assigned_lead_model(self):
        report = dict(
            REVISIONS,
            role="lead",
            model="anthropic/claude-sonnet-5-5",
            focus_id=context.focus_digest(""),
            findings=[],
        )
        env = dict(
            RUN,
            PR="7",
            REVIEW_HEAD=REVISIONS["head_sha"],
            REVIEW_BASE=REVISIONS["base_sha"],
            REVIEW_RESULT=json.dumps(report),
            REVIEW_ATTEMPT="primary",
        )
        pr = {
            "state": "open",
            "draft": False,
            "head": {"sha": env["REVIEW_HEAD"]},
            "base": {"ref": "main"},
        }
        base = {"object": {"sha": env["REVIEW_BASE"]}}
        with (
            patch.dict(os.environ, env),
            patch.object(
                routine, "api", side_effect=[pr, base, pr, base, pr, base, {}]
            ) as api,
        ):
            with self.assertRaises(ValueError):
                routine.publish()
            self.assertEqual(api.call_count, 2)
            os.environ["REVIEW_ATTEMPT"] = "fallback"
            with redirect_stdout(io.StringIO()):
                routine.publish()
            self.assertEqual(api.call_args.args[1]["state"], "success")


class ReusableWorkflowTests(unittest.TestCase):
    def test_reusable_workflows_checkout_controller_repo_into_isolated_path(self):
        for path in (ROUTINE_REUSABLE, FINAL_REUSABLE):
            with self.subTest(path=path.name):
                data = yaml.safe_load(path.read_text())
                on_key = True if True in data else "on"
                self.assertIn("workflow_call", data[on_key])
                first_job = next(iter(data["jobs"].values()))
                checkout = first_job["steps"][0]
                self.assertEqual(checkout["with"]["repository"], "Pick-Your-AI/.github")
                self.assertEqual(checkout["with"]["path"], ".pullfrog-controller")
                self.assertIn("controller-ref", checkout["with"]["ref"])

    def test_callers_delegate_to_reusable_workflows_with_required_permissions(self):
        routine_caller = yaml.safe_load(ROUTINE_CALLER.read_text())
        self.assertEqual(
            routine_caller["jobs"]["review"]["uses"],
            "./.github/workflows/pullfrog-routine-reusable.yml",
        )
        self.assertEqual(
            routine_caller["jobs"]["review"]["permissions"]["pull-requests"], "write"
        )
        self.assertEqual(
            routine_caller["jobs"]["review"]["permissions"]["statuses"], "write"
        )

        final_caller = yaml.safe_load(FINAL_CALLER.read_text())
        self.assertEqual(
            final_caller["jobs"]["final"]["uses"],
            "./.github/workflows/pullfrog-final-reusable.yml",
        )
        self.assertEqual(
            final_caller["jobs"]["final"]["permissions"]["checks"], "write"
        )
        self.assertEqual(
            final_caller["jobs"]["final"]["permissions"]["id-token"], "write"
        )

    def test_final_verified_previous_check_accepts_reusable_job_name_prefix(self):
        candidate = {"pr": 7, "base_sha": "b" * 40, "head_sha": "a" * 40, "repository_review_focus": ""}
        record = {"id": 99}
        for job_name in ("Register final review", "final / Register final review"):
            with self.subTest(job_name=job_name):
                jobs_payload = {"jobs": [{"id": 123, "name": job_name, "conclusion": "success"}]}
                with (
                    patch.object(final, "request", return_value=jobs_payload),
                    patch.object(
                        final.subprocess,
                        "run",
                        return_value=SimpleNamespace(returncode=0, stdout=b"log"),
                    ),
                    patch.object(context, "logged_review", return_value=True),
                ):
                    self.assertTrue(final.verified_previous_check(record, "555", candidate))

    def test_context_verified_publication_accepts_reusable_job_name_prefix(self):
        pr = {"base": {"sha": "b" * 40}}
        pull_request = context.GitHub("example/repo", 7, "token")
        run_payload = {
            "conclusion": "success",
            "path": ".github/workflows/pullfrog-routine.yml",
            "event": "pull_request_target",
            "head_sha": "b" * 40,
            "run_attempt": 1,
        }
        for job_name in ("publish", "review / publish"):
            with self.subTest(job_name=job_name):
                jobs_payload = {"jobs": [{"id": 123, "name": job_name, "conclusion": "success"}]}
                with (
                    patch.object(pull_request, "request", side_effect=[run_payload, jobs_payload]),
                    patch.object(
                        context.subprocess,
                        "run",
                        return_value=SimpleNamespace(returncode=0, stdout=b"log"),
                    ),
                    patch.object(context, "logged_review", return_value=True),
                ):
                    self.assertTrue(pull_request.verified_publication("555", pr, "a" * 40, ""))
