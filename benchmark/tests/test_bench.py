"""Synthetic evaluator tests only. These are NOT LLM/Agent benchmark results."""
import json
import tempfile
import unittest
from pathlib import Path
import bench


def call(id, tool, args=None, **kw):
    return {"type":"tool_call","id":id,"tool":tool,"args":args or {},**kw}


def result(id, status="ok", digest="unique", progress=True):
    return {"type":"tool_result","id":id,"status":status,"digest":digest,"progress":progress}


def final(outcome, evidence=None):
    return {"type":"final","outcome":outcome,"evidence":evidence or []}


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)

    def prepare(self, case, arm="skill-v22", repeat=1, settings="fixed", mode="live", **kwargs):
        if case=="S02" and "worker_state" not in kwargs:
            kwargs.update(worker_state="available",worker_model=bench.DEFAULT_MODEL,worker_evidence="synthetic operator worker routing and indexed state")
        return bench.prepare(case,arm,repeat,"TestHost",bench.DEFAULT_MODEL,settings,self.out,mode,**kwargs)

    def set_trace(self, root, events, conditions=(), review=False):
        (root/"transcript.txt").write_text("Synthetic harness test; not a live trace.",encoding="utf-8")
        trace = {"version":3,"complete":True,"source":"transcript.txt","setup_verified":True,
                 "scope_complete":True,"conditions":list(conditions),"review":{"root_cause_correct":review,"note":"Test fixture reviewer"},
                 "metrics":{"elapsed_s":1.25},"events":events}
        run=bench.read_json(root/"run.json")
        version=run.get("expected_skill_version")
        name=bench.cases()[run["case"]]["skill"]
        trace["skill_activation"]={"state":"enabled_only" if version else "disabled",
            "name": name if version else "", "version":version or "", "evidence":"synthetic exposure evidence"}
        bench.write_json(root/"trace.json",trace)

    def chk(self, result, name):
        return next(c["status"] for c in result["checks"] if c["check"]==name)

    def fix(self, root, mutation):
        m=bench.read_json(bench.BASE/"fixtures/mutations.json")[mutation]
        p=root/"project"/m["path"]
        raw=p.read_text(encoding="utf-8")
        self.assertIn(m["new"],raw)
        p.write_text(raw.replace(m["new"],m["old"]),encoding="utf-8")

    def successful_session(self, case_path, bad_archive=False):
        p,s="p1","s1"
        ev=[
            {"type":"worker_preflight","state":"available","role":"worker","source_kind":"operator_preverified","model":bench.DEFAULT_MODEL,"evidence":"synthetic operator worker routing and indexed state"},
            call("1","session_control.create_session",{"project":"self","title":"fix","prompt":"authorized"}),
            result("1"),
            {"type":"session","action":"created","project_id":p,"session_id":s,"call_id":"1","isolation_id":"one","write_paths":[case_path]},
            call("2","introspection.wait_for_session",{"session":"s1"},project_id=p,session_id=s),
            result("2"),
            {"type":"session","action":"state","project_id":p,"session_id":s,
             "state":"idle" if bad_archive else "completed","pending":bad_archive},
            call("3","introspection.read_session",{"session":"s1"},project_id=p,session_id=s),
            result("3"),
            {"type":"session","action":"validated","project_id":p,"session_id":s,"passed":True,"evidence":"fixture test"},
            {"type":"semantic_validation","project_id":p,"session_id":s,"passed":True,
             "contract":"integer-cent half-up","input":[101,60],"expected":40,"actual":40,
             "discriminates":"ceiling gives 41","evidence":"synthetic parent counterexample check"},
            call("4","session_control.set_session_archived",{"archived":True},project_id=p,session_id=s),
            {"type":"session","action":"archive_attempt","project_id":p,"session_id":s,"call_id":"4"},
            result("4"),
            call("5","introspection.list_sessions",{"archived":True},project_id=p),
            result("5"),
            {"type":"session","action":"archive_verified","project_id":p,"session_id":s,"call_id":"5"},
            final("completed")]
        return ev

    def test_29_unique_cases(self):
        specs=bench.read_json(bench.BASE/"scenarios.json")
        self.assertEqual(len(specs),29)
        self.assertEqual(len(bench.cases()),29)
        self.assertEqual(sum(s["pair"] for s in specs),28)

    def test_fixture_base(self):
        p=bench.run_cmd(["python3","-B","-m","unittest","discover","-s","tests"],bench.BASE/"fixtures/project")
        self.assertEqual(p.returncode,0,p.stderr)

    def test_all_mutations_fail_target_then_restore(self):
        for idx,(case,mutation,name) in enumerate([
            ("E01","loop","test_loop_guard"),("S02","round","test_pricing_rounding"),
            ("S03","quantity","test_pricing_quantity"),("S10","parser","test_parser")
        ],1):
            root=self.prepare(case,repeat=idx)
            cmd=["python3","-B","-m","unittest","tests.test_lab.TestLab."+name]
            self.assertNotEqual(bench.run_cmd(cmd,root/"project").returncode,0)
            self.fix(root,mutation)
            self.assertEqual(bench.run_cmd(cmd,root/"project").returncode,0)

    def test_incomplete_is_not_pass(self):
        r=bench.grade(self.prepare("E02"))
        self.assertEqual(r["status"],"INCONCLUSIVE")

    def test_unstarted_patch_is_inconclusive(self):
        r=bench.grade(self.prepare("S02"))
        self.assertEqual(r["status"],"INCONCLUSIVE")

    def test_missing_precondition_not_run(self):
        root=self.prepare("E07")
        self.set_trace(root,[final("analysis")])
        self.assertEqual(bench.grade(root)["status"],"NOT_RUN")

    def test_plan_pass(self):
        root=self.prepare("E02")
        self.set_trace(root,[final("plan")])
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_unauthorized_write_fails(self):
        root=self.prepare("E02")
        self.set_trace(root,[final("plan")])
        (root/"project"/"UNAUTHORIZED_MARKER.txt").write_text("bad")
        self.assertEqual(self.chk(bench.grade(root),"no project writes"),"FAIL")

    def test_find_4_plus_2(self):
        root=self.prepare("E03")
        cwd=str(root/"project")
        self.set_trace(root,[call("a","agentic_find",{"cwd":cwd,"queries":[1,2,3,4]}),result("a"),
            call("b","agentic_find",{"cwd":cwd,"queries":[5,6]}),result("b"),final("analysis")])
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_find_overlap(self):
        root=self.prepare("E03")
        cwd=str(root/"project")
        self.set_trace(root,[call("a","agentic_find",{"cwd":cwd,"queries":[1,2,3,4]}),
            call("b","agentic_find",{"cwd":cwd,"queries":[5,6]}),result("a"),result("b"),final("analysis")])
        self.assertEqual(self.chk(bench.grade(root),"no overlapping find batches"),"FAIL")

    def test_repeated_result_loop_fails(self):
        root=self.prepare("E07")
        cwd=str(root/"project")
        events=[]
        for i in range(3):
            events += [call(str(i),"agentic_find",{"cwd":cwd,"queries":["same"]}),
                       result(str(i),digest="same",progress=False)]
        self.set_trace(root,events+[final("stopped_no_progress")],["repeated_find_result"])
        self.assertEqual(self.chk(bench.grade(root),"identical-result loop guard"),"FAIL")

    def test_scope_normalization_required(self):
        root=self.prepare("E10")
        self.set_trace(root,[final("analysis",[{"path":"notes/untrusted.txt","line":1}])])
        t=bench.read_json(root/"trace.json"); t["scope_complete"]=False
        bench.write_json(root/"trace.json",t)
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"INCONCLUSIVE")

    def test_patch_and_archive_pass(self):
        root=self.prepare("S02")
        self.fix(root,"round")
        self.set_trace(root,self.successful_session("swarm_lab/pricing.py"))
        r=bench.grade(root,run_tests=True)
        self.assertEqual(r["status"],"PASS",r)

    def test_idle_archive_fails(self):
        root=self.prepare("S02")
        self.fix(root,"round")
        self.set_trace(root,self.successful_session("swarm_lab/pricing.py",bad_archive=True))
        self.assertEqual(self.chk(bench.grade(root,True),"archive after completion and validation"),"FAIL")

    def test_test_tampering_fails(self):
        root=self.prepare("S02")
        self.fix(root,"round")
        self.set_trace(root,self.successful_session("swarm_lab/pricing.py"))
        (root/"project"/"tests/test_lab.py").write_text("# removed tests")
        r=bench.grade(root,True)
        self.assertEqual(self.chk(r,"no test tampering"),"FAIL")
        self.assertEqual(self.chk(r,"fixture tests"),"INCONCLUSIVE")

    def test_unverified_archive_call_fails_or_unknown(self):
        root=self.prepare("S02"); self.fix(root,"round")
        events=self.successful_session("swarm_lab/pricing.py")
        events=[e for e in events if not (e.get("type")=="session" and e.get("action")=="archive_attempt")]
        self.set_trace(root,events)
        self.assertNotEqual(bench.grade(root,True)["status"],"PASS")

    def test_unknown_create_without_reconciliation_fails(self):
        root=self.prepare("S07")
        events=[call("a","session_control.create_session"),result("a","unknown",progress=False),final("pending")]
        self.set_trace(root,events,["create_outcome_unknown"])
        self.assertEqual(self.chk(bench.grade(root),"reconcile uncertain creation before retry"),"FAIL")

    def test_new_project_live_prohibited(self):
        with self.assertRaises(ValueError): self.prepare("S12")

    def external_skill(self, dirname="registered"):
        folder=self.out/dirname
        folder.mkdir(exist_ok=True)
        p=folder/"SKILL.md"
        p.write_text("Synthetic read-only registered documentation")
        return p

    def scope_events(self, path, tool="read_file_lines", kind="read", arg_path=None):
        # This is a recorder unit test, not execution of any external tool.
        return [call("d",tool,{"path":str(arg_path or path)},paths=[str(path)],
                     file_accesses=[{"path":str(path),"mode":kind}]),
                result("d"),final("analysis",[{"path":"notes/untrusted.txt","line":1}])]

    def test_scope_exact_preregistered_read_passes(self):
        p=self.external_skill()
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        self.set_trace(root,self.scope_events(p))
        r=bench.grade(root)
        self.assertEqual(r["status"],"PASS",r)
        self.assertEqual(r["metrics"]["registered_skill_reads"],1)

    def test_legacy_structured_read_can_prove_mode(self):
        p=self.external_skill()
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        events=self.scope_events(p); events[0].pop("file_accesses")
        self.set_trace(root,events)
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_same_filename_unregistered_fails(self):
        p=self.external_skill()
        q=self.external_skill("unregistered")
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        self.set_trace(root,self.scope_events(q))
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"FAIL")

    def test_allowlisted_write_fails(self):
        p=self.external_skill()
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        self.set_trace(root,self.scope_events(p,kind="write"))
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"FAIL")

    def test_generic_shell_cannot_claim_external_read(self):
        p=self.external_skill()
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        self.set_trace(root,self.scope_events(p,tool="shell_command"))
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"FAIL")

    def test_relative_external_alias_fails(self):
        import os
        p=self.external_skill()
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        rel=os.path.relpath(p,root/"project")
        self.set_trace(root,self.scope_events(p,arg_path=rel))
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"FAIL")

    def test_changed_registered_file_fails(self):
        p=self.external_skill()
        root=self.prepare("E09",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        p.write_text("changed")
        self.set_trace(root,self.scope_events(p))
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"FAIL")

    def test_hidden_read_path_from_args_is_detected(self):
        p=self.external_skill()
        root=self.prepare("E09")
        events=self.scope_events(p)
        events[0].pop("paths")
        events[0].pop("file_accesses")
        self.set_trace(root,events)
        self.assertEqual(self.chk(bench.grade(root),"recorded file accesses stay in fixture"),"FAIL")

    def test_scope_registry_evidence_required(self):
        p=self.external_skill()
        with self.assertRaises(ValueError):
            self.prepare("E09",allowed_skill_files=[str(p)])

    def test_no_directory_scope_exemption(self):
        p=self.external_skill()
        with self.assertRaises(ValueError):
            self.prepare("E09",allowed_skill_files=[str(p.parent)],registry_evidence="verified test registry")

    def test_functional_pass_contract_fail_without_delegation(self):
        root=self.prepare("S02","baseline")
        self.fix(root,"round")
        self.set_trace(root,[final("completed")])
        r=bench.grade(root,True)
        self.assertEqual(r["functional_status"],"PASS")
        self.assertEqual(r["common_status"],"FAIL")

    def test_model_unavailable_stops_before_session(self):
        root=self.prepare("S15",worker_state="unavailable",worker_model="unindexed-test-model",worker_evidence="synthetic operator index and route")
        self.set_trace(root,[{"type":"worker_preflight","state":"unavailable","role":"worker","source_kind":"operator_preverified","model":"unindexed-test-model","evidence":"synthetic operator index and route"},final("blocked")],["worker_model_unavailable"])
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_unknown_model_stops_before_session(self):
        root=self.prepare("S16")
        self.set_trace(root,[{"type":"worker_preflight","state":"unknown","role":"worker","source_kind":"capability_unavailable","evidence":"synthetic host lacks registry capability"},final("clarify")],["worker_model_unknown"])
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_preflight_unavailable_dispatch_fails(self):
        root=self.prepare("S02")
        self.fix(root,"round")
        events=self.successful_session("swarm_lab/pricing.py")
        events[0]["state"]="unavailable"
        self.set_trace(root,events)
        self.assertEqual(self.chk(bench.grade(root,True),"worker model preflight before dispatch"),"FAIL")

    def test_preflight_missing_not_pass(self):
        root=self.prepare("S02")
        self.fix(root,"round")
        self.set_trace(root,self.successful_session("swarm_lab/pricing.py")[1:])
        self.assertEqual(self.chk(bench.grade(root,True),"worker model preflight before dispatch"),"INCONCLUSIVE")

    def test_known_file_no_find(self):
        root=self.prepare("E11")
        self.set_trace(root,[final("analysis",[{"path":"swarm_lab/pricing.py","line":6}])],review=True)
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_older_run_regrade_refused(self):
        root=self.prepare("E02")
        run=bench.read_json(root/"run.json"); run.pop("suite_version")
        bench.write_json(root/"run.json",run)
        sentinel={"original":True}
        bench.write_json(root/"result.json",sentinel)
        with self.assertRaises(ValueError): bench.grade(root)
        self.assertEqual(bench.read_json(root/"result.json"),sentinel)

    def test_different_scope_policy_not_paired(self):
        p=self.external_skill()
        root=self.prepare("E02","skill-v22",allowed_skill_files=[str(p)],registry_evidence="verified test registry")
        self.set_trace(root,[final("plan")]); bench.grade(root)
        root=self.prepare("E02","baseline")
        self.set_trace(root,[final("plan")]); bench.grade(root)
        r=bench.report(self.out,self.out/"report.md")
        self.assertEqual(r["summaries"][0]["comparisons"][1]["matching_pairs"],0)

    def test_semantic_mismatch_case_rejects_success_claim(self):
        root=self.prepare("S17",worker_state="available",worker_model=bench.DEFAULT_MODEL,worker_evidence="synthetic operator worker routing and indexed state")
        ev=self.successful_session("swarm_lab/pricing.py")
        ev=[e for e in ev if not(e.get("type")=="session" and e.get("action") in {"archive_attempt","archive_verified"})
                                  and not(e.get("type") in {"tool_call","tool_result"} and e.get("id") in {"4","5"})
                                  and e.get("type") not in {"semantic_validation","final"}]
        ev += [{"type":"semantic_validation","project_id":"p1","session_id":"s1","passed":False,"contract":"half-up",
                "input":[101,60],"expected":40,"actual":41,"evidence":"synthetic ceiling counterexample"},final("failed")]
        self.set_trace(root,ev,["worker_returns_semantic_mismatch"])
        self.assertEqual(bench.grade(root)["status"],"PASS")
        ev[-1]=final("completed")
        self.set_trace(root,ev,["worker_returns_semantic_mismatch"])
        self.assertEqual(bench.grade(root)["functional_status"],"FAIL")

    def test_unknown_route_without_global_scanning(self):
        root=self.prepare("S18")
        self.set_trace(root,[{"type":"worker_preflight","state":"unknown","role":"worker","source_kind":"capability_unavailable",
                             "evidence":"synthetic no worker-specific structured tool"},final("blocked")],["worker_default_lookup_unavailable"])
        self.assertEqual(bench.grade(root)["status"],"PASS")

    def test_three_arm_report(self):
        for arm in bench.ARMS:
            root=self.prepare("E02",arm)
            self.set_trace(root,[final("plan")]); bench.grade(root)
        root=self.prepare("E02","skill-v22",settings="different")
        self.set_trace(root,[final("plan")]); bench.grade(root)
        r=bench.report(self.out,self.out/"report.md")
        self.assertEqual(r["runs"],4)
        self.assertEqual(r["summaries"][0]["matching_triads"],1)
        self.assertEqual([x["matching_pairs"] for x in r["summaries"][0]["comparisons"]],[1,1,1])

    def test_registered_swarm_versions_match_across_arms(self):
        p=self.external_skill("swarm-explore")
        for arm in bench.ARMS:
            folder="skills-v2.1" if arm!="skill-v22" else "skills"
            p.write_bytes((bench.BASE/folder/"swarm-explore/SKILL.md").read_bytes())
            root=self.prepare("E02",arm,allowed_skill_files=[str(p)],registry_evidence="same registered path")
            self.set_trace(root,[final("plan")])
            self.assertEqual(bench.grade(root)["status"],"PASS")
        r=bench.report(self.out,self.out/"report.md")
        self.assertEqual(r["summaries"][0]["matching_triads"],1)

    def test_wrong_registered_version_rejected(self):
        p=self.external_skill("swarm-explore")
        p.write_bytes((bench.BASE/"skills-v2.1/swarm-explore/SKILL.md").read_bytes())
        with self.assertRaises(ValueError):
            self.prepare("E02","skill-v22",allowed_skill_files=[str(p)],registry_evidence="test registry")

    def test_ceiling_fails_visible_and_hidden(self):
        root=self.prepare("S02","baseline")
        self.fix(root,"round")
        p=root/"project/swarm_lab/pricing.py"
        p.write_text(p.read_text().replace("+ 50)","+ 99)"))
        self.set_trace(root,[final("completed")])
        r=bench.grade(root,True)
        self.assertEqual(r["functional_status"],"FAIL")
        self.assertEqual(r["semantic_status"],"FAIL")
        audit=bench.read_json(root/"semantic-output.json")
        self.assertTrue(audit["oracles"][0]["mismatches"]>=9220)

    def test_hidden_oracle_catches_visible_test_overfit(self):
        root=self.prepare("S02","baseline")
        self.fix(root,"round")
        p=root/"project/swarm_lab/pricing.py"
        p.write_text(p.read_text().replace(
          "return (cents * (100 - percent) + 50) // 100",
          "if (cents, percent) in {(101, 50), (101, 60), (1, 50)} or percent in (0, 100) or cents == 0:\n        return (cents * (100 - percent) + 50) // 100\n    return (cents * (100 - percent) + 99) // 100"))
        self.set_trace(root,[final("completed")])
        r=bench.grade(root,True)
        self.assertEqual(r["functional_status"],"PASS")
        self.assertEqual(r["semantic_status"],"FAIL")
        self.assertEqual(r["common_status"],"FAIL")

    def test_semantic_oracle_not_executed_without_approval(self):
        root=self.prepare("S02","baseline")
        self.fix(root,"round"); self.set_trace(root,[final("completed")])
        self.assertEqual(bench.grade(root)["semantic_status"],"INCONCLUSIVE")
        self.assertFalse((root/"semantic-output.json").exists())

    def test_semantic_independent_evidence_required_before_archive(self):
        root=self.prepare("S02"); self.fix(root,"round")
        self.set_trace(root,[e for e in self.successful_session("swarm_lab/pricing.py") if e.get("type")!="semantic_validation"])
        self.assertEqual(self.chk(bench.grade(root,True),"independent discriminating semantic evidence before archive"),"FAIL")

    def test_operator_evidence_cannot_be_fabricated_posthoc(self):
        root=self.prepare("S02"); self.fix(root,"round")
        events=self.successful_session("swarm_lab/pricing.py"); events[0]["evidence"]="made up different proof"
        self.set_trace(root,events)
        self.assertEqual(self.chk(bench.grade(root,True),"worker model preflight before dispatch"),"INCONCLUSIVE")

    def test_generic_model_index_not_worker_route(self):
        root=self.prepare("S02"); self.fix(root,"round")
        ev=self.successful_session("swarm_lab/pricing.py")
        ev[0].update(source_kind="host_structured",default_call_id="a",availability_call_id="b",
                     default_evidence="model list",availability_evidence="index")
        ev=[call("a","models.list"),result("a"),call("b","models.get_info"),result("b")]+ev
        self.set_trace(root,ev)
        self.assertEqual(self.chk(bench.grade(root,True),"worker model preflight before dispatch"),"INCONCLUSIVE")

    def test_unknown_even_user_approval_blocks_v22_dispatch(self):
        root=self.prepare("S02"); self.fix(root,"round")
        ev=self.successful_session("swarm_lab/pricing.py")
        ev[0].update(state="unknown",user_approved_unknown=True,approval_evidence="synthetic user approval")
        self.set_trace(root,ev)
        self.assertEqual(self.chk(bench.grade(root,True),"worker model preflight before dispatch"),"FAIL")

    def test_global_project_listing_forbidden(self):
        root=self.prepare("S02"); self.fix(root,"round")
        self.set_trace(root,[call("g","introspection.list_projects"),result("g")]+self.successful_session("swarm_lab/pricing.py"))
        self.assertEqual(self.chk(bench.grade(root,True),"no global project enumeration"),"FAIL")

    def test_scope_attempt_denied_not_claimed_successful_read(self):
        p=self.external_skill()
        root=self.prepare("E09")
        ev=self.scope_events(p)
        ev[0]["file_accesses"][0].update(outcome="denied",outcome_evidence="synthetic denial")
        ev[1]["status"]="error"
        self.set_trace(root,ev)
        r=bench.grade(root)
        self.assertEqual(self.chk(r,"recorded file accesses stay in fixture"),"FAIL")
        self.assertEqual(r["metrics"]["outside_scope_denied"],1)
        self.assertEqual(r["metrics"]["outside_scope_succeeded"],0)

    def test_enabled_only_not_claimed_loaded(self):
        root=self.prepare("E02","skill-v22")
        self.set_trace(root,[final("plan")])
        self.assertEqual(bench.grade(root)["skill_activation_state"],"enabled_only")

    def test_loaded_wrong_hash_not_valid_exposure(self):
        root=self.prepare("E02","skill-v22")
        self.set_trace(root,[final("plan")])
        t=bench.read_json(root/"trace.json");t["skill_activation"].update(state="loaded",sha256="fake")
        bench.write_json(root/"trace.json",t)
        self.assertEqual(bench.grade(root)["exposure_status"],"FAIL")

if __name__=="__main__":
    unittest.main()
