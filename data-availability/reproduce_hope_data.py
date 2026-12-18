"""Hope data availability: reproducible analysis of saved qualitative coding.

This standalone, standard-library Python program regenerates data tables from
the reviewed coding inputs. The local edition verifies all original episode
fingerprints and archived paragraph IDs and checks the case-document excerpts.
The shareable draft uses pseudonymized adjudicated inputs, retains the original
evidence IDs, and suppresses direct quotations and episode titles.
"""
from xml.etree import ElementTree as ET
import hashlib, sys
import argparse
from base64 import b85decode
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import zlib




def atomic_csv(path, rows, first_fields):
    fields = list(dict.fromkeys([*first_fields, *(key for row in rows for key in row)]))
    with NamedTemporaryFile(dir=path.parent, encoding="utf-8-sig", newline="", delete=False,
                            mode="w", suffix=".csv") as stream:
        stage = Path(stream.name)
        try:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({
                    key: json.dumps(value, ensure_ascii=False, sort_keys=True)
                    if isinstance(value, (list, dict)) else value for key, value in row.items()
                })
        except BaseException:
            stage.unlink(missing_ok=True)
            raise
    try:
        stage.chmod(0o644)
        stage.replace(path)
    finally:
        stage.unlink(missing_ok=True)


SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT = "http://schemas.openxmlformats.org/package/2006/content-types"


def column_letter(number):
    letters = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def worksheet_xml(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    final_cell = f"{column_letter(len(rows[0]))}{len(rows)}"
    yield f'<worksheet xmlns="{SHEET_NS}"><dimension ref="A1:{final_cell}"/>'
    yield ('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
           'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><sheetData>')
    for index, row in enumerate(rows, start=1):
        yield f'<row r="{index}">'
        for number, value in enumerate(row, start=1):
            if len(value) > 32767:
                raise ValueError(f"{path.name} contains text too long for an Excel cell")
            # Excel's string escape form also has to be escaped when it occurs literally.
            value = re.sub(r'_(?=x[0-9a-fA-F]{4}_)', '_x005F_', value)
            value = "".join(
                f"_x{ord(ch):04X}_" if (ord(ch) < 32 and ch not in "\t\n\r") or ord(ch) in (65534, 65535)
                else ch for ch in value
            )
            value = escape(value, {"\r": "&#13;"})
            yield (f'<c r="{column_letter(number)}{index}" t="inlineStr">'
                   f'<is><t xml:space="preserve">{value}</t></is></c>')
        yield "</row>"
    yield f'</sheetData><autoFilter ref="A1:{final_cell}"/></worksheet>'


def write_workbook(folder, sheet_names, name="Hope_Evidence_Provisional.xlsx"):
    target = folder / name
    with NamedTemporaryFile(dir=folder, suffix=".xlsx", delete=False) as file:
        stage = Path(file.name)
    try:
        with ZipFile(stage, "w", compression=ZIP_DEFLATED, compresslevel=6) as book:
            def add(name, xml):
                # Use a fixed ZIP timestamp so identical data produces identical bytes.
                book.writestr(ZipInfo(name), xml.encode("utf-8"), compress_type=ZIP_DEFLATED)

            sheets, workbook_links, worksheet_types = [], [], []
            for index, (filename, label) in enumerate(sheet_names.items(), start=1):
                filename_in_book = f"worksheets/sheet{index}.xml"
                sheets.append(f'<sheet name={quoteattr(label)} sheetId="{index}" r:id="rId{index}"/>')
                workbook_links.append(
                    f'<Relationship Id="rId{index}" Type="{DOC_REL}/worksheet" Target="{filename_in_book}"/>'
                )
                worksheet_types.append(
                    f'<Override PartName="/xl/{filename_in_book}" '
                    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                )
                add(f"xl/{filename_in_book}", "".join(worksheet_xml(folder / filename)))
            add("[Content_Types].xml", f'<Types xmlns="{CONTENT}">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/xl/workbook.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                + "".join(worksheet_types) + "</Types>")
            add("_rels/.rels", f'<Relationships xmlns="{PACKAGE_REL}">'
                f'<Relationship Id="rId1" Type="{DOC_REL}/officeDocument" Target="xl/workbook.xml"/>'
                '</Relationships>')
            add("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{PACKAGE_REL}">'
                + "".join(workbook_links) + "</Relationships>")
            add("xl/workbook.xml", f'<workbook xmlns="{SHEET_NS}" xmlns:r="{DOC_REL}">'
                "<bookViews><workbookView/></bookViews><sheets>" + "".join(sheets) + "</sheets></workbook>")
        stage.chmod(0o644)
        stage.replace(target)
    finally:
        stage.unlink(missing_ok=True)
    return target.name


def exact_unique(rows, field):
    result = {row[field]: row for row in rows}
    if "" in result or len(result) != len(rows):
        raise ValueError(f"Expected distinct and nonempty {field} values")
    return result


def listed_ids(value):
    return [part.strip() for part in value.replace(" | ", ";").split(";") if part.strip()]


def flatten_emotions(reviews, sources):
    mentions, links = [], []
    for source_id, review in sorted(reviews.items()):
        for position, record in enumerate(review["records"], 1):
            anchor = record["evidence"]
            base = {
                "source_id": source_id, "interview_unit": sources[source_id]["interview_unit"],
                "emotion_record_number": position, "goal_account_id": record.get("goal_id", ""),
                "pathway_id": record.get("pathway_id", ""), "voice": record["voice"],
            }
            mentions.append({
                **base, **{k: v for k, v in record.items() if k not in {"links", "evidence", "goal_id", "pathway_id", "voice"}},
                "emotion_paragraph_id": anchor["paragraph_id"], "emotion_quote": anchor["quote"],
                "emotion_evidence_ids": anchor.get("evidence_ids", []),
                "emotion_speaker_attribution_note": anchor.get("speaker_attribution_note", ""),
            })
            for link in record["links"]:
                evidence = link["evidence"]
                links.append({
                    **base, "emotion_paragraph_id": anchor["paragraph_id"],
                    **{k: v for k, v in link.items() if k != "evidence"},
                    "link_paragraph_id": evidence["paragraph_id"], "link_quote": evidence["quote"],
                    "link_evidence_ids": evidence.get("evidence_ids", []),
                    "link_speaker_attribution_note": evidence.get("speaker_attribution_note", ""),
                })
    return mentions, links


def join_constructs(coded, inventory, mentions):
    goals = exact_unique(coded["goals"], "goal_account_id")
    path_map = exact_unique(coded["pathway_crosswalk"], "pathway_id")
    incidence = defaultdict(list)
    goal_only = defaultdict(list)
    for emotion in mentions:
        if emotion["pathway_id"]:
            incidence[emotion["pathway_id"]].append(emotion)
        elif emotion["goal_account_id"]:
            goal_only[emotion["goal_account_id"]].append(emotion)
    by_case = defaultdict(list)
    for row in inventory.values():
        for case in dict.fromkeys(listed_ids(row.get("case_ids", ""))):
            by_case[case].append(row["source_id"])

    known_paths = {row["pathway_id"] for row in coded["chains"] if row["pathway_id"]}
    supplemental_paths = [
        {
            "goal_account_id": goal["goal_account_id"],
            "shared_rq3_source_id": goal["episode_unit"],
            "pathway_id": tie["source"], "pathway": tie["basis"],
            "tie_id": tie["id"], "tie_status": tie["status"],
            "pathway_origin": "Supplemental transcript review",
            "pathway_evidence_ids": " | ".join(tie["source_element_evidence_ids"]),
            "goal_pathway_tie_evidence_ids": " | ".join(tie["evidence_ids"]),
        }
        for goal in goals.values() for tie in json.loads(goal["ties"] or "[]")
        if tie["type"] == "pathway_for_goal" and tie["source"] not in known_paths
    ]
    chains = [*coded["chains"], *supplemental_paths]
    chain_goal_ids = {row["goal_account_id"] for row in chains}
    joined = []
    for row in [*chains, *(goal for gid, goal in goals.items() if gid not in chain_goal_ids)]:
        goal_id = row["goal_account_id"]
        path_id = row.get("pathway_id", "")
        goal = goals.get(goal_id, {})
        case_id = row.get("case_id", goal.get("rq1_case_id", ""))
        source_id = row.get("shared_rq3_source_id", "").strip()
        if not source_id and goal.get("episode_unit") in inventory:
            source_id = goal["episode_unit"]
        if not source_id:
            candidates = by_case[case_id]
            if len(candidates) == 1:
                source_id = candidates[0]
        origin = inventory.get(source_id, {})
        status = origin.get("review_status", "source_not_exactly_linked")
        path_emotions = incidence[path_id]
        scoped_goal_emotions = goal_only[goal_id]
        if path_emotions:
            emotion_link_status = "linked_to_pathway"
        elif scoped_goal_emotions:
            emotion_link_status = "linked_to_goal_only"
        elif status == "reviewed":
            emotion_link_status = "reviewed_no_match_to_this_construct"
        elif status == "reviewed_no_eligible_emotion":
            emotion_link_status = "reviewed_no_eligible_emotion_in_source"
        else:
            emotion_link_status = status
        path_row = path_map.get(path_id, {})
        joined.append({
            "source_id": source_id, "case_id": case_id,
            "interview_unit": origin.get("interview_unit") or goal.get("transcript_unit", ""),
            "goal_account_id": goal_id,
            "reporting_goal_id": goal.get("reporting_goal_id", ""),
            "goal": row.get("goal", "") or goal.get("goal", ""),
            "goal_status": row.get("goal_status", "") or goal.get("goal_status", ""),
            "goal_evidence_ids": listed_ids(row["goal_evidence_ids"]) if "row_id" in row
                                 else json.loads(goal.get("goal_evidence_ids") or "[]"),
            "pathway_id": path_id, "reporting_pathway_id": path_row.get("reporting_pathway_id", ""),
            "pathway": row.get("pathway", ""), "pathway_status": row.get("pathway_status", ""),
            "pathway_origin": row.get("pathway_origin", "RQ1 pathway register" if path_id else ""),
            "tie_id": row.get("tie_id", ""),
            "pathway_realization": row.get("pathway_realization", ""), "tie_status": row.get("tie_status", ""),
            "pathway_evidence_ids": listed_ids(row.get("pathway_evidence_ids", "")),
            "goal_pathway_tie_evidence_ids": listed_ids(row.get("goal_pathway_tie_evidence_ids", "")),
            "barrier_link_code": row.get("barrier_link_code", ""), "barrier_warrant": row.get("barrier_link_warrant", ""),
            "barrier_description": coded["integrated_barriers"].get(path_id, ""),
            "barrier_evidence_ids": listed_ids(row.get("barrier_evidence_ids", "")),
            "barrier_paragraph_ids": listed_ids(row.get("barrier_paragraph_ids", "")),
            "source_emotion_review_status": status, "emotion_link_status": emotion_link_status,
            "pathway_emotion_records": [[e["source_id"], e["emotion_record_number"]] for e in path_emotions],
            "goal_only_emotion_records": [[e["source_id"], e["emotion_record_number"]] for e in scoped_goal_emotions],
            "pathway_emotion_paragraph_ids": [e["emotion_paragraph_id"] for e in path_emotions],
            "goal_only_emotion_paragraph_ids": [e["emotion_paragraph_id"] for e in scoped_goal_emotions],
            "pathway_emotion_labels": [e["emotion_label"] for e in path_emotions],
            "goal_only_emotion_labels": [e["emotion_label"] for e in scoped_goal_emotions],
            "pathway_emotion_evidence_ids": [e["emotion_evidence_ids"] for e in path_emotions],
            "goal_only_emotion_evidence_ids": [e["emotion_evidence_ids"] for e in scoped_goal_emotions],
            "pathway_emotion_voice": [e["voice"] for e in path_emotions],
            "goal_only_emotion_voice": [e["voice"] for e in scoped_goal_emotions],
        })
    return joined


def results(coded, inventory, joined, mentions, links):
    summary = []
    approved = [row for row in inventory.values() if row["interview_unit"]]
    completed = {"reviewed", "reviewed_no_eligible_emotion"}
    units = {row["interview_unit"] for row in approved}
    incomplete = {row["interview_unit"] for row in approved if row["review_status"] not in completed}
    human = {row["interview_unit"] for row in approved
             if row["review_status"] in completed and row["reviewed_source_format"] == "interview_or_panel"}
    noninterviews = {row["interview_unit"] for row in approved
                     if row["review_status"] in completed and row["reviewed_source_format"] != "interview_or_panel"}
    coverage = Counter(row["review_status"] for row in inventory.values())
    for label, measure, denominator in (
        ("Audited transcript versions", len(approved), ""),
        ("Distinct source units after confirmed repeat consolidation", len(units), ""),
        ("Fully reviewed source units", len(units - incomplete), len(units)),
        ("Fully reviewed human interview or panel units", len(human - incomplete), ""),
        ("Reviewed non-interview units", len(noninterviews - human), ""),
        ("Originally coded goal accounts", len(coded["goals"]), ""),
        ("Goal accounts after confirmed repeat consolidation", len(coded["reporting_goals"]), ""),
        ("Reviewed RQ1 pathway records", len({r["pathway_id"] for r in coded["chains"] if r["pathway_id"]}), ""),
        ("Supplemental pathway ties", sum(r["pathway_origin"] == "Supplemental transcript review" for r in joined), ""),
        ("Reporting pathways after confirmed repeat consolidation", len(coded["reporting_pathways"]), ""),
        ("Recoded emotion mentions across transcript versions", len(mentions), ""),
        ("Emotion links across transcript versions", len(links), ""),
    ):
        summary.append({"analysis": "Coverage", "category": label, "count": measure, "denominator": denominator})
    for key, value in sorted(coverage.items()):
        summary.append({"analysis": "Source disposition", "category": key, "count": value, "denominator": len(inventory)})
    for label, rows, field in (
        ("RQ1 goal configuration", coded["reporting_goals"], "deduplicated_configuration"),
        ("RQ2 beneficiary influence", coded["reporting_pathways"], "response_code"),
        ("RQ3 burden allocation", coded["reporting_pathways"], "burden_side_recorded"),
        ("RQ3 relief", coded["reporting_pathways"], "relief_code"),
        ("RQ3 reported outcome (earlier exact-match cohort)", coded["integrated_pathways"], "outcome_code"),
        ("RQ3 reported outcome (current pathway register)", coded["reporting_pathways"], "prior_rq3_outcome_code"),
        ("RQ2 role and response judgement", coded["reporting_pathways"], "judgement_code"),
    ):
        for key, count in sorted(Counter(row[field] or "Unrecorded" for row in rows).items()):
            summary.append({"analysis": label, "category": key, "count": count, "denominator": len(rows)})
    # Count each fully reviewed human interview once per category.
    human -= incomplete
    exposure = {
        "Any coded emotion": mentions,
        "Explicitly attributed response to goal, pathway, barrier or outcome": [
            row for row in links
            if row["support"] == "explicit_attribution"
            and row["direction"] in {"target_to_emotion", "mutual"}
            and row["target"] in {"goal", "pathway", "barrier", "outcome"}
        ],
        "Explicit emotion link to reported performed action": [
            row for row in links
            if row["support"] == "explicit_attribution"
            and row["direction"] in {"emotion_to_target", "mutual"}
            and row["target"] in {"action", "pathway", "agency"}
            and row["action_status"] == "performed"
        ],
        "Explicit emotion link to stalled, abandoned or forgone action": [
            row for row in links
            if row["support"] == "explicit_attribution"
            and row["direction"] in {"emotion_to_target", "mutual"}
            and row["target"] in {"action", "pathway", "agency"}
            and row["action_status"] in {"stalled", "abandoned", "explicit_non_action"}
        ],
    }
    for key, rows in exposure.items():
        interview_units = {row["interview_unit"] for row in rows}
        summary.append({
            "analysis": "Interview evidence pattern", "category": key,
            "count": len(interview_units & human), "denominator": len(human),
        })
    for label, rows, field in (
        ("Interview emotion category", mentions, "category"),
        ("Interview emotion source mode", mentions, "voice"),
        ("Interview link support", links, "support"),
    ):
        interview_sets = defaultdict(set)
        for row in rows:
            if row["interview_unit"] in human:
                interview_sets[row[field]].add(row["interview_unit"])
        for key, interviews in sorted(interview_sets.items()):
            summary.append({
                "analysis": label, "category": key, "count": len(interviews),
                "denominator": len(human),
            })
    return summary


def transcript_check(rows, folder):
    filenames = {path.name: path for path in folder.iterdir() if path.is_file()}
    results = []
    for row in rows:
        if not row["interview_unit"]:
            continue
        filename = row["filename"]
        source = filenames.get(filename)
        expected = row.get("file_sha256") or row.get("expected_original_sha256", "")
        actual = sha256(source.read_bytes()).hexdigest() if source else ""
        if source is None:
            status = "archived_reference" if row["text_origin"] == "Preserved full transcript text" else "not_found"
        elif not expected:
            status = "no_original_hash_in_manifest"
        elif actual == expected:
            status = "exact_file_match"
        else:
            status = "different_file"
        results.append({
            "source_id": row["source_id"], "filename": filename, "status": status,
            "expected_sha256": expected, "observed_sha256": actual,
        })
    return results


DIRECTION_LABELS = {
    "choice": "Choice, resolve or plan",
    "action": "Action performed",
    "stall": "Stalled, abandoned or forgone",
    "pathway": "Pathway shaped emotion",
    "barrier": "Barrier shaped emotion",
}
FORWARD = {"choice", "action", "stall"}
REVERSE = {"pathway", "barrier"}
DIRECTION_STATUS = {
    "resolve": "choice", "planned": "choice", "performed": "action",
    "stalled": "stall", "abandoned": "stall", "explicit_non_action": "stall",
}
JOINT_LABELS = ("Emotion to action only", "Both directions", "Pathway or barrier to emotion only", "Neither direction documented")

def direction_analysis(inventory, mentions, links):
    human = defaultdict(list)
    for row in inventory.values():
        if row["reviewed_source_format"] == "interview_or_panel" and row["review_status"] in {"reviewed", "reviewed_no_eligible_emotion"}:
            human[row["interview_unit"]].append(row["source_id"])
    by_emotion = {(r["source_id"],r["emotion_record_number"]):r for r in mentions}
    memberships = defaultdict(set)
    evidence = []
    for link in links:
        unit, direction, target = (link[k] for k in ("interview_unit","direction","target"))
        if unit not in human or link["support"] != "explicit_attribution":
            continue
        groups = []
        if direction in {"emotion_to_target", "mutual"} and target in {"goal", "pathway", "agency", "action"}:
            group = DIRECTION_STATUS.get(link.get("action_status"))
            if group:
                groups.append(group)
        if direction in {"target_to_emotion", "mutual"} and target in REVERSE:
            groups.append(target)
        for group in groups:
            memberships[unit].add(group)
            record = by_emotion[(link["source_id"],link["emotion_record_number"])]
            evidence.append(link | {"figure_category":DIRECTION_LABELS[group],
                "speaker":record["speaker"], "experiencer":record["experiencer"],
                "emotion_note":record["emotion_label"], "emotion_quote":record["emotion_quote"],
                "emotion_evidence_ids":record["emotion_evidence_ids"]})
    cases=[]
    summary=Counter()
    for unit, sources in sorted(human.items()):
        m=memberships[unit]
        forward=bool(m & FORWARD)
        reverse=bool(m & REVERSE)
        label=JOINT_LABELS[{(True,False):0,(True,True):1,(False,True):2,(False,False):3}[forward,reverse]]
        summary.update(m)
        summary[label]+=1
        summary["forward"]+=forward
        summary["reverse"]+=reverse
        cases.append(dict(interview_unit=unit,source_versions=sources,combination=label,
                          emotion_to_decision_or_action=forward,pathway_or_barrier_to_emotion=reverse,
                          **{k:k in m for k in DIRECTION_LABELS}))
    return cases, evidence, summary

def rebuild_core(coded, output, transcripts, labels):
    args = argparse.Namespace(output=output, transcripts=transcripts)
    inventory = exact_unique(coded["inventory"], "source_id")
    reviews = exact_unique(coded["reviews"], "source_id")
    for sid, review in reviews.items():
        if review["transcript_sha256"] != inventory[sid]["transcript_sha256"]:
            raise ValueError(f"Reviewed text fingerprint changed for {sid}")
    mentions, links = flatten_emotions(reviews, inventory)
    joined = join_constructs(coded, inventory, mentions)
    relationships = [
        {"goal_account_id": row["goal_account_id"], "source_id": row["episode_unit"], **tie}
        for row in coded["goals"] for tie in json.loads(row["ties"] or "[]")
    ]
    case_directions, direction_evidence, direction_counts = direction_analysis(inventory, mentions, links)
    direction_rows = [{"pattern": DIRECTION_LABELS.get(k, k), "interviews": direction_counts[k],
                        "denominator": len(case_directions)} for k in
                      (*DIRECTION_LABELS, "forward", "reverse", *JOINT_LABELS)]
    tables = {
        "hope_goal_pathway_barrier_emotion.csv": (joined, ["source_id", "case_id", "goal_account_id", "pathway_id"]),
        "hope_construct_evidence.csv": (coded["construct_evidence"], ["case_id", "goal_account_id", "pathway_id", "evidence_id"]),
        "hope_emotion_evidence.csv": (mentions, ["source_id", "interview_unit", "emotion_record_number", "emotion_paragraph_id"]),
        "hope_emotion_links.csv": (links, ["source_id", "interview_unit", "emotion_record_number", "link_paragraph_id"]),
        "hope_episode_inventory.csv": (list(inventory.values()), ["source_id", "interview_unit", "filename", "review_status"]),
        "hope_goal_relationships.csv": (relationships, ["goal_account_id", "source_id", "id", "type", "source", "target"]),
        "hope_goal_crosswalk.csv": (coded["goals"], ["goal_account_id", "reporting_goal_id"]),
        "hope_reporting_goals.csv": (coded["reporting_goals"], ["goal_account_id","episode_unit"]),
        "hope_pathway_crosswalk.csv": (coded["pathway_crosswalk"], ["pathway_id", "reporting_pathway_id"]),
        "hope_rq2_rq3_pathway_results.csv": (coded["reporting_pathways"], ["pathway_id", "transcript_unit"]),
        "hope_rq123_integrated.csv": (coded["integrated_pathways"], ["pathway_id", "case_id"]),
        "hope_results_counts.csv": (results(coded, inventory, joined, mentions, links), ["analysis", "category", "count", "denominator"]),
    }
    extra = [
        ("hope_emotion_directions.csv", direction_rows, ["pattern"], "Emotion direction counts"),
        ("hope_interview_directions.csv", case_directions, ["interview_unit"], "Emotion by interview"),
        ("hope_direction_evidence.csv", direction_evidence, ["interview_unit","source_id","figure_category"], "Direction evidence"),
    ]
    supplement_154_routes = coded.get("records_supplement_154", [])
    if supplement_154_routes:
        source = supplement_154_routes[0]["source_id"]
        episode_goals = [row for row in coded["goals"] if row["episode_unit"] == source]
        episode_mentions = [row for row in mentions if row["source_id"] == source]
        episode_links = [row for row in links if row["source_id"] == source]
        counts = [
            {"domain":domain,"measure":measure,"count":count}
            for domain,measure,count in [
                ("Coverage","Complete transcript paragraphs",inventory[source]["paragraph_count"]),
                ("RQ1","Goal accounts",len(episode_goals)),
                ("RQ1","Goal accounts with pathway and agency ties",sum(row["configuration"]=="B" for row in episode_goals)),
                ("RQ1","Goal accounts with pathway only",sum(row["configuration"]=="P" for row in episode_goals)),
                ("RQ1","Pathway records",len(supplement_154_routes)),
                ("RQ2","Actor-role entries",len(coded["actor_roles_supplement_154"])),
                ("Emotion","Emotion mentions",len(episode_mentions)),
                ("Emotion","Emotion links",len(episode_links)),
            ]
        ]
        for domain, items, field in [
            ("RQ2 response",supplement_154_routes,"actor_response_code"),
            ("RQ3 burden",supplement_154_routes,"burden_side"),
            ("RQ3 stage",supplement_154_routes,"approach_status"),
            ("RQ3 relief",supplement_154_routes,"relief_status"),
            ("Emotion voice",episode_mentions,"voice"),
            ("Emotion direction",episode_links,"direction"),
        ]:
            counts.extend({"domain":domain,"measure":key,"count":value}
                          for key,value in sorted(Counter(row[field] for row in items).items()))
        extra.append((labels["summary154_file"],counts,["domain","measure"],labels["summary154_sheet"]))
    for key,name,title,fields in [
        ("records_supplement_154",labels["routes154_file"],labels["routes154_sheet"],["source_id","goal_account_id","pathway_id"]),
        ("actor_roles_supplement_154",labels["roles154_file"],labels["roles154_sheet"],["goal_account_id","pathway_id","role"]),
        ("additional_repeat_pairs","hope_additional_repeat_pairs.csv","Additional repeat pairs",["kept_interview","repeat_source"]),
        ("records_supplement_155_156",labels["routes155_file"],labels["routes155_sheet"],["source_id","goal_account_id","pathway_id"]),
        ("actor_roles_supplement_155_156",labels["roles155_file"],labels["roles155_sheet"],["source_id","goal_account_id","pathway_id","role"]),
        ("supplement_155_156_review_notes",labels["notes155_file"],labels["notes155_sheet"],["source_id","filename"]),
    ]:
        if key in coded:
            extra.append((name,coded[key],fields,title))
    tables.update({name:(rows,fields) for name,rows,fields,_ in extra})
    if args.transcripts:
        tables["hope_source_checks.csv"] = (transcript_check(list(inventory.values()), args.transcripts),
                                            ["source_id", "filename", "status"])
    args.output.mkdir(parents=True, exist_ok=True)
    for name, (rows, fields) in tables.items():
        atomic_csv(args.output / name, rows, fields)
    display_names = (
        "Goal pathway barrier emotion", "Construct evidence", "Emotion evidence",
        "Emotion links", "Episode inventory", "Goal relationships", "Goal crosswalk", "Reporting goals",
        "Pathway crosswalk", "RQ2 and RQ3 pathways", "Integrated RQ results",
        "Descriptive results",
        *(item[3] for item in extra),
        "Source checks",
    )
    workbook = write_workbook(args.output, dict(zip(tables, display_names)))
    return workbook


STATUSES = (
    "Already coded",
    "Existing transcript detail",
    "Additional named-source evidence",
    "Case-only detail",
    "Already coded outside public cohort",
    "Unmatched case source",
    "Newly located supplemental interview",
    "Beneficiary result open",
)
ADDITIONS = (
    "Named-source addition",
    "Named source corroborates existing decision",
    "Case-only elaboration",
    "Unmatched source",
    "Supplemental transcript matched",
    "Later context only",
    "No new evidence of the event",
)
FIELDS = (
    "event_id", "case_key", "case_name", "actor", "beneficiary", "decision", "decision_stage",
    "decision_status", "outcome", "outcome_stage", "outcome_status", "beneficiary_result_type",
    "additional_source_status", "source_note", "limit", "public_interview_units",
    "public_source_ids", "excluded_source_ids", "existing_pathway_ids", "reporting_pathway_ids",
    "existing_evidence_ids", "transcript_locators", "decision_doc_locators", "outcome_doc_locators",
    "decision_anchors", "outcome_anchors", "supplemental_episode_ids",
    "additional_public_interviews", "additional_public_pathways",
)

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def write_case_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
                for key, value in row.items()
            })

def unique(seq):
    return list(dict.fromkeys(seq))

def case_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for piece in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(piece)
    return digest.hexdigest()

def normal(text):
    return " ".join(text.split())

def read_document(path):
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for position, node in enumerate(root.find("w:body", ns).findall(".//w:p", ns), 1):
        value = normal("".join(p.text or "" for p in node.findall(".//w:t", ns)))
        if value:
            paragraphs.append({
                "text": value, "xml_paragraph_position": position,
                "word_para_id": node.get("{http://schemas.microsoft.com/office/word/2010/wordml}paraId", ""),
            })
    return paragraphs

def references(inputs):
    evidence = defaultdict(set)
    location_ids = set()
    for row in read_csv(inputs / "hope_construct_evidence.csv"):
        loc = row["paragraph_id"]
        if loc:
            location_ids.add(loc)
            if row["evidence_id"]:
                evidence[row["evidence_id"]].add(loc)
    for table, roles in (
        ("emotion_evidence", ("emotion",)), ("emotion_links", ("link",)),
        ("direction_evidence", ("emotion", "link")),
    ):
        for row in read_csv(inputs / f"hope_{table}.csv"):
            for role in roles:
                loc = row[f"{role}_paragraph_id"]
                location_ids.add(loc)
                for evidence_id in json.loads(row[f"{role}_evidence_ids"]):
                    evidence[evidence_id].add(loc)
    # The archived private transcript remains visible in its crosswalk even if its
    # full text was intentionally withheld from the public evidence package.
    return evidence, location_ids

def compile_crosswalk(inputs, script_root, case_root, decisions, paragraphs):
    verify_transcripts = True
    cases = decisions["cases"]
    inventory = {r["source_id"]: r for r in read_csv(inputs / "hope_episode_inventory.csv")}
    by_path = defaultdict(list)
    for row in read_csv(inputs / "hope_goal_pathway_barrier_emotion.csv"):
        if row["pathway_id"]:
            by_path[row["pathway_id"]].append(row)
    known_ids, known_locations = references(inputs)

    for version in paragraphs.values():
        known_locations.update(version)

    documents = {}
    inventory_hashes = {row[field] for row in inventory.values()
                        for field in ("file_sha256", "expected_original_sha256") if row[field]}
    source_register = []
    case_units = {}
    for case_key, case in cases.items():
        public = case["public_source_ids"]
        excluded = case["excluded_source_ids"]
        if any(not inventory[s]["interview_unit"] or inventory[s]["source_status"] != "available" for s in public):
            raise ValueError(f"Public source roster changed for {case_key}")
        if any(inventory[s]["source_status"] != "out_of_scope" for s in excluded):
            raise ValueError(f"Archived source roster changed for {case_key}")
        units = unique(inventory[s]["interview_unit"] for s in public)
        case_units[case_key] = units
        selected = {**case["documents"], **case.get("supplemental_documents", {})}
        for role, relative in selected.items():
            supplemental = role in case.get("supplemental_documents", {})
            source_root = script_root if supplemental else case_root
            root_label = "Podcast/Script" if supplemental else "CaseStudy"
            episode_id = f"{case_key}-{role}" if supplemental else ""
            path = source_root / relative
            digest = case_sha256(path)
            if digest != case["document_sha256"][role]:
                raise ValueError(f"Selected version is different from the adjudicated source: {path}")
            matched = case.get("matched_transcript_sources", {}).get(role)
            if matched and (matched not in public or digest != inventory[matched]["file_sha256"]):
                raise ValueError(f"Matched transcript differs from current inventory: {path}")
            if supplemental and not matched and digest in inventory_hashes:
                raise ValueError(f"Supplemental transcript now matches a frozen inventory version: {path}")
            paragraphs = read_document(path)
            documents[case_key, role] = (paragraphs, digest, relative, root_label, episode_id)
            source_register.append({
                "case_key": case_key, "case_name": case["display_name"], "document_role": role,
                "relative_path": relative, "source_root": root_label,
                "supplemental_episode_id": episode_id,
                "sha256": digest, "nonempty_paragraph_count": len(paragraphs),
                "public_source_ids": public, "public_interview_units": units, "excluded_source_ids": excluded,
            })

    index = {}
    results = []
    for entry in decisions["events"]:
        key = entry["case_key"]
        case = cases[key]
        if entry["decision_status"] not in STATUSES or entry["decision_status"] == STATUSES[-1]:
            raise ValueError(f"Unknown decision status for {entry['event_id']}")
        if entry["outcome_status"] not in STATUSES or entry["additional_source_status"] not in ADDITIONS:
            raise ValueError(f"Unknown outcome or addition status for {entry['event_id']}")
        source_ids = case["public_source_ids"] + case["excluded_source_ids"]
        permitted_prefixes = [*source_ids, *(inventory[s]["case_ids"] for s in source_ids)]
        reporting_paths = []
        for pathway in entry["existing_pathway_ids"]:
            matches = by_path.get(pathway, [])
            if not matches or not any(match["source_id"] in source_ids for match in matches):
                raise ValueError(f"Pathway is not in a matched source: {pathway}")
            reporting_paths.extend(match["reporting_pathway_id"] for match in matches if match["reporting_pathway_id"])
        for evidence_id in entry["existing_evidence_ids"]:
            if evidence_id not in known_ids and evidence_id not in known_locations:
                raise ValueError(f"Unrecognized original evidence reference: {evidence_id}")
            if not any(evidence_id.startswith(prefix) for prefix in permitted_prefixes):
                raise ValueError(f"Original evidence outside the matched source inventory: {evidence_id}")
        for locator in entry["transcript_locators"]:
            if not any(locator.startswith(prefix) for prefix in permitted_prefixes):
                raise ValueError(f"Transcript locator outside matched source inventory: {locator}")
            if verify_transcripts and locator not in known_locations:
                raise ValueError(f"Unknown transcript locator: {locator}")

        anchors = {}
        for relation in ("decision", "outcome"):
            rows = []
            for role, ordinal, quote in entry[f"{relation}_anchors"]:
                paragraphs, digest, relative, root_label, episode_id = documents[key, role]
                record = paragraphs[ordinal-1]
                if quote not in record["text"]:
                    raise ValueError(f"Quote differs from {relative}, nonempty paragraph {ordinal}: {quote}")
                # These are supplemental document locators, not newly minted Hope evidence IDs.
                prefix = episode_id or f"CD-{key}-{role}"
                locator = f"{prefix}-P{ordinal:06d}"
                span = {
                    "doc_locator": locator, "relative_path": relative, "source_root": root_label,
                    "supplemental_episode_id": episode_id, "sha256": digest,
                    "nonempty_paragraph": ordinal, "xml_paragraph_position": record["xml_paragraph_position"],
                    "word_para_id": record["word_para_id"], "quote": quote,
                }
                rows.append(span)
                item_key = (locator, quote)
                if item_key not in index:
                    index[item_key] = {
                        **span,
                        "case_key": key, "event_ids": [], "warrant_roles": [],
                    }
                index[item_key]["event_ids"].append(entry["event_id"])
                index[item_key]["warrant_roles"].append(relation)
            if not rows:
                raise ValueError(f"Missing case locator for {entry['event_id']} {relation}")
            anchors[relation] = rows

        results.append({
            **entry,
            "case_name": case["display_name"],
            "existing_pathway_ids": unique(entry["existing_pathway_ids"]),
            "reporting_pathway_ids": unique(reporting_paths),
            "public_interview_units": case_units[key],
            "public_source_ids": case["public_source_ids"],
            "excluded_source_ids": case["excluded_source_ids"],
            "decision_doc_locators": unique(x["doc_locator"] for x in anchors["decision"]),
            "outcome_doc_locators": unique(x["doc_locator"] for x in anchors["outcome"]),
            "decision_anchors": anchors["decision"], "outcome_anchors": anchors["outcome"],
            "supplemental_episode_ids": unique(x["supplemental_episode_id"]
                for spans in anchors.values() for x in spans if x["supplemental_episode_id"] and x["supplemental_episode_id"].split("-")[-1] not in case.get("matched_transcript_sources",{})),
            "additional_public_interviews": 0, "additional_public_pathways": 0,
        })
    if len({r["event_id"] for r in results}) != len(results):
        raise ValueError("Duplicate decision records")
    if {r["case_key"] for r in results} != set(cases):
        raise ValueError("One or more selected cases were not adjudicated")
    evidence_rows = [{
        **row, "event_ids": unique(row["event_ids"]), "warrant_roles": unique(row["warrant_roles"]),
    } for row in index.values()]
    return results, source_register, evidence_rows

def summarize(rows, cases):
    decisions = Counter(row["decision_status"] for row in rows)
    outcomes = Counter(row["outcome_status"] for row in rows)
    additions = Counter(row["additional_source_status"] for row in rows)
    named = [row for row in rows if row["decision_status"] == STATUSES[2] or row["outcome_status"] == STATUSES[2]]
    public_units = sorted({unit for row in rows for unit in row["public_interview_units"]})
    supplemental_units = {unit for row in rows for unit in row["supplemental_episode_ids"]}
    return {
        "case_studies": len(cases),
        "cases_with_linked_public_or_supplemental_interviews": len({r["case_key"] for r in rows if r["public_interview_units"] or r["supplemental_episode_ids"]}),
        "supplemental_interview_episodes": len(supplemental_units),
        "linked_public_and_supplemental_episode_units": len(public_units) + len(supplemental_units),
        "cases_matched_to_public_interviews": len({r["case_key"] for r in rows if r["public_interview_units"]}),
        "matching_public_interview_units": len(public_units),
        "decision_records": len(rows),
        "decision_evidence": {status: decisions[status] for status in STATUSES},
        "outcome_evidence": {status: outcomes[status] for status in STATUSES},
        "additional_source_status": {status: additions[status] for status in ADDITIONS},
        "records_with_additional_named_source_claims": len(named),
        "cases_with_additional_named_source_claims": len({r["case_key"] for r in named}),
        "additional_named_outcomes_by_result_type": dict(Counter(
            r["beneficiary_result_type"] for r in rows if r["outcome_status"] == STATUSES[2]
        )),
        "public_interviews_added": sum(r["additional_public_interviews"] for r in rows),
        "public_pathways_added": sum(r["additional_public_pathways"] for r in rows),
    }


FOLLOWTHROUGH_STAGES = (
    "Individual later action", "Cohort participation only", "Engagement during support", "Provision documented",
)
FOLLOWTHROUGH_FIELDS = (
    "interview_unit", "interview", "provider_response", "outcome", "provision", "action", "limit",
    "original_evidence_ids", "native_paragraph_locators", "anchors",
)
PROVIDER_DISPOSITIONS = (
    "Delivery changed", "Support only", "New or parallel route", "Unresolved", "No linked response",
)
PROVIDER_FIELDS = (
    "interview_unit", "interview", "disposition", "assessment", "source_versions",
    "original_evidence_ids", "native_paragraph_locators", "transcript_paragraphs_screened",
)
ACTION_EFFECTS = ("Advanced", "Changed", "Stopped")
ACTION_FIELDS = (
    "interview_unit", "interview", "focal_route", "effect", "stage", "action_actor",
    "assessment", "original_evidence_ids", "native_paragraph_locators", "quotes",
)
ANCHOR = "Pathway-by-pathway evidence register"
PROJECT_REPORT = Path("Research_Reports/Across_RQs")
REVIEW_FOLDER = PROJECT_REPORT / "Emotion_Review"
DOCUMENT = PROJECT_REPORT / "RQ123_Pathway_Burdens/Article_Figure/Hope_Choice_Burden_Outcome_Provisional_Manuscript_Text.docx"
KEYS = ("source_id","emotion_record_number","direction","target","link_paragraph_id","action_status")
STATUS_LABELS = {
    "Clear":"Clear same-route sequence",
    "Unclear":"Unclear sequence",
    "Different route":"Different or replacement route",
    "Distinct links":"Separate accounts or feelings",
}

def read_rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def edge_key(row):
    return tuple(row[field] for field in KEYS)

def ordered_unique(values):
    return list(dict.fromkeys(values))

def evidence_parts(rows):
    exact=ordered_unique(e for r in rows for field in ("emotion_evidence_ids","link_evidence_ids")
                         for e in json.loads(r[field]))
    locators=ordered_unique(r[field] for r in rows for field in ("emotion_paragraph_id","link_paragraph_id"))
    return exact,locators

def link_evidence(inputs, decisions, paragraphs=None):
    tables = lambda stem: read_rows(inputs / f"hope_{stem}.csv")
    units = {r["interview_unit"]: r for r in tables("interview_directions") if r["combination"]=="Both directions"}
    reviews = {r["interview_unit"]:r for r in decisions["reviews"]}
    if set(units)!=set(reviews) or len(reviews)!=len(decisions["reviews"]):
        raise ValueError("The reviewed roster differs from Figure 9's both-direction cohort.")
    inventory = {r["source_id"]:r for r in tables("episode_inventory")}
    exact_index={edge_key(r):r for r in tables("direction_evidence")}
    constructs=tables("construct_evidence")
    contextual=defaultdict(list)
    for source, paragraph, role, quote in decisions["context_spans"]:
        if paragraphs is not None and quote not in paragraphs[source][paragraph]:
            raise ValueError(f"Contextual excerpt differs from the audited transcript at {paragraph}: {quote}")
        ids=ordered_unique(r["evidence_id"] for r in constructs if r["paragraph_id"]==paragraph
                           and r["evidence_id"] and r["exact_quote"] and quote in r["exact_quote"])
        contextual[inventory[source]["interview_unit"]].append(dict(
            source_id=source,paragraph_id=paragraph,role=role,quote=quote,evidence_ids=ids))
    result=[]
    for unit,r in reviews.items():
        items=[exact_index[edge_key(key)] for key in r["evidence_keys"]]
        if any(edge["interview_unit"]!=unit for edge in items) or r["status"] not in STATUS_LABELS:
            raise ValueError(f"Evidence attributed to the wrong review: {unit}.")
        if paragraphs is not None:
            for edge in items:
                for quote, location in (("emotion_quote","emotion_paragraph_id"),("link_quote","link_paragraph_id")):
                    if edge[quote] not in paragraphs[edge["source_id"]][edge[location]]:
                        raise ValueError(f"Stored evidence differs from transcript at {edge[location]}.")
        ids, locators=evidence_parts(items)
        spans=contextual[unit]
        ids=ordered_unique(ids+[e for span in spans for e in span["evidence_ids"]])
        locators=ordered_unique(locators+[span["paragraph_id"] for span in spans])
        if not (ids or locators):
            raise ValueError(f"No auditable references for {unit}.")
        filenames=[inventory[source]["filename"] for source in json.loads(units[unit]["source_versions"])]
        result.append(dict(interview_unit=unit,status=r["status"],status_label=STATUS_LABELS[r["status"]],
                           action_actor=r["response_actor"],focal_route=r["focal_route"],assessment=r["assessment"],
                           original_evidence_ids=ids,native_paragraph_locators=locators,
                           transcript_versions=filenames,context_verified=paragraphs is not None,evidence=items,context_spans=spans))
    return result

def action_review(rows, decisions, paragraphs=None):
    clear = {r["interview_unit"]: r for r in rows if r["status"] == "Clear"}
    if set(clear) != set(decisions) or set(clear) != set(PRIMARY_CLEAR):
        raise ValueError("The action review must cover every clear interview exactly once.")
    results = []
    for source, decision in decisions.items():
        linked = clear[source]
        effect, stage = decision["effect"], decision["stage"]
        if effect not in ACTION_EFFECTS or stage not in ("Reported action", "Reported offer"):
            raise ValueError(f"Invalid action coding for {source}.")
        if stage == "Reported offer" and effect != "Changed":
            raise ValueError(f"Offer coded as an enacted next step for {source}.")
        if paragraphs is not None:
            for location, quote in decision["quotes"]:
                if quote not in paragraphs[source][location]:
                    raise ValueError(f"Action excerpt differs from the audited transcript at {location}.")
        locators = ordered_unique(
            linked["native_paragraph_locators"] + [place for place, _ in decision["quotes"]]
        )
        results.append(dict(
            interview_unit=source,
            interview=PRIMARY_CLEAR[source],
            focal_route=linked["focal_route"],
            action_actor=linked["action_actor"],
            original_evidence_ids=linked["original_evidence_ids"],
            native_paragraph_locators=locators,
            **decision,
        ))
    return sorted(results, key=lambda r: (ACTION_EFFECTS.index(r["effect"]), r["interview_unit"]))

def evidence_reference_index(inputs):
    # Original references can come from the linked evidence table or the construct crosswalk.
    anchors_by_id = defaultdict(set)
    for r in read_rows(inputs / "hope_construct_evidence.csv"):
        if r["evidence_id"] and r["paragraph_id"]:
            anchors_by_id[r["evidence_id"]].add(r["paragraph_id"])
    for book, roles in (
        ("emotion_evidence", ("emotion",)), ("emotion_links", ("link",)),
        ("direction_evidence", ("emotion", "link")),
    ):
        for r in read_rows(inputs / f"hope_{book}.csv"):
            for role in roles:
                for evidence_id in json.loads(r[f"{role}_evidence_ids"]):
                    anchors_by_id[evidence_id].add(r[f"{role}_paragraph_id"])
    return anchors_by_id


def provider_review(inputs, decisions, paragraphs=None):
    cohort = {
        r["interview_unit"]: json.loads(r["source_versions"])
        for r in read_rows(inputs / "hope_interview_directions.csv")
        if r["combination"] == "Both directions"
    }
    inventory = {r["source_id"]: r for r in read_rows(inputs / "hope_episode_inventory.csv")}
    with decisions.open(encoding="utf-8", newline="") as source:
        coded = list(csv.DictReader(source, delimiter="\t"))
    if len(coded) != len(cohort) or {r["interview_unit"] for r in coded} != set(cohort):
        raise ValueError("The provider review must cover each independent interview exactly once.")

    anchors_by_id = evidence_reference_index(inputs)
    result = []
    for item in coded:
        unit = item["interview_unit"]
        versions = cohort[unit]
        locators = item["paragraphs"].split(";")
        ids = item["evidence_ids"].split(";") if item["evidence_ids"] else []
        if item["disposition"] not in PROVIDER_DISPOSITIONS or any(
            re.fullmatch(r"(?:SRC\d+|TR-[0-9A-F]+|BRU-EP\d+)-P\d+", loc) is None for loc in locators
        ):
            raise ValueError(f"Invalid provider disposition or source locator for {unit}")
        for evidence_id in ids:
            if not anchors_by_id[evidence_id].intersection(locators):
                raise ValueError(f"{evidence_id} cannot be tied to the selected paragraphs for {unit}")
        length = sum(int(inventory[version]["paragraph_count"]) for version in versions)
        if paragraphs is not None:
            transcript = {loc: text for version in versions for loc, text in paragraphs[version].items()}
            if missing := set(locators) - set(transcript):
                raise ValueError(f"Paragraphs outside the audited versions for {unit}: {sorted(missing)}")
            for loc, quote in PROVIDER_CHECKS.get(unit, {}).items():
                if quote not in transcript[loc]:
                    raise ValueError(f"Provider-response excerpt differs from {loc}")
            if sum(len(paragraphs[version]) for version in versions) != length:
                raise ValueError(f"Transcript inventory count differs for {unit}")
        result.append(dict(
            interview_unit=unit, interview=PROVIDER_NAMES.get(unit, inventory[versions[0]]["filename"].removesuffix(".docx")),
            disposition=item["disposition"], assessment=item["assessment"], source_versions=versions,
            original_evidence_ids=ids, native_paragraph_locators=locators,
            transcript_paragraphs_screened=length,
        ))
    return sorted(result, key=lambda row: (PROVIDER_DISPOSITIONS.index(row["disposition"]), row["interview_unit"]))

def followthrough_review(inputs, providers, decisions, paragraphs=None):
    cohort = {
        row["interview_unit"]: row for row in providers
        if row["disposition"] in ("Delivery changed", "Support only")
    }
    if set(cohort) != set(decisions):
        raise ValueError("Follow-through decisions must cover the delivery-change and support interviews.")
    references = evidence_reference_index(inputs)
    outcomes = []
    for unit, reviewed in cohort.items():
        decision = decisions[unit]
        locators = list(decision["anchors"])
        if reviewed["disposition"] != decision["expected_response"] or decision["outcome"] not in FOLLOWTHROUGH_STAGES:
            raise ValueError(f"Follow-through decision conflicts with the provider audit for {unit}")
        if not locators:
            raise ValueError(f"No transcript location for {unit}")
        for evidence_id in decision["evidence_ids"]:
            if not references[evidence_id].intersection(locators):
                raise ValueError(f"{evidence_id} cannot be tied to a selected paragraph for {unit}")
        if paragraphs is not None:
            transcript = {
                loc: text for version in reviewed["source_versions"] for loc, text in paragraphs[version].items()
            }
            for locator, quotes in decision["anchors"].items():
                if locator not in transcript or any(quote not in transcript[locator] for quote in quotes):
                    raise ValueError(f"Follow-through excerpt differs from audited transcript at {locator}")
        outcomes.append(dict(
            interview_unit=unit, interview=reviewed["interview"], provider_response=reviewed["disposition"],
            original_evidence_ids=decision["evidence_ids"], native_paragraph_locators=locators,
            **decision,
        ))
    return sorted(outcomes, key=lambda row: (
        PROVIDER_DISPOSITIONS.index(row["provider_response"]),
        FOLLOWTHROUGH_STAGES.index(row["outcome"]),
        row["interview_unit"],
    ))

def write_sequence_csv(path, rows, fields=None):
    if fields is None:
        fields = ["interview_unit", "status_label", "action_actor", "focal_route", "assessment",
                  "original_evidence_ids", "native_paragraph_locators", "transcript_versions",
                  "evidence", "context_spans"]
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        export=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore")
        export.writeheader()
        for row in rows:
            export.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v, (list, dict)) else v for k,v in row.items()})


# One offline entry point for the original and pseudonymized data editions.
def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def validate_transcript_table(coded, source_dir):
    expected = {r["source_id"]: r for r in coded["inventory"] if r["interview_unit"]}
    rows = defaultdict(list)
    with (source_dir / "transcript_paragraphs.csv").open(encoding="utf-8-sig", newline="") as stream:
        for r in csv.DictReader(stream):
            rows[r["source_id"]].append((r["paragraph_id"], r["text"]))
    if set(expected) != set(rows):
        raise ValueError("The source roster differs from the reviewed manuscript roster.")
    for sid, paragraphs in rows.items():
        source = expected[sid]
        if len(paragraphs) != int(source["paragraph_count"]):
            raise ValueError(f"Paragraph count differs for {sid}")
        fingerprint = sha256(json.dumps(paragraphs, ensure_ascii=False).encode()).hexdigest()
        if fingerprint != source["transcript_sha256"]:
            raise ValueError(f"Text or paragraph IDs differ for {sid}")
        if len({pid for pid, _ in paragraphs}) != len(paragraphs):
            raise ValueError(f"Duplicate paragraph ID in {sid}")
    checks = transcript_check(list(expected.values()), source_dir / "episodes")
    unacceptable = [r for r in checks if r["status"] not in {"exact_file_match", "archived_reference"}]
    if unacceptable:
        raise ValueError("An original interview source is missing or differs from the reviewed file.")
    return {key: dict(pairs) for key, pairs in rows.items()}

def episode_profiles(output, coded):
    inventory = coded["inventory"]
    human = sorted({r["interview_unit"] for r in inventory
                    if r["reviewed_source_format"] == "interview_or_panel"
                    and r["review_status"] in {"reviewed","reviewed_no_eligible_emotion"}})
    src = {r["source_id"]:r["interview_unit"] for r in inventory}
    group = defaultdict(list)
    for r in coded["reporting_goals"]:
        group[src.get(r["episode_unit"],r["episode_unit"])].append(r)
    profiles=[]
    for unit in human:
        rows=group[unit]; ct=Counter(r["deduplicated_configuration"] for r in rows)
        ids={v:[] for v in ("Goals","Pathways","Agency")}
        for r in rows:
            ids["Goals"]+=json.loads(r["all_goal_evidence_ids"])
            for tie in json.loads(r["ties"] or "[]"):
                if tie["status"]=="Evidenced":
                    key={"pathway_for_goal":"Pathways","agency_for_goal":"Agency"}.get(tie["type"])
                    if key:ids[key]+=tie["evidence_ids"]
        profiles.append(dict(interview_unit=unit,goal_accounts=len(rows),pathway_only=ct["P"],both=ct["B"],agency_only=ct["A"],neither=ct["G"],**{k.lower()+"_evidence_ids":json.dumps(list(dict.fromkeys(v))) for k,v in ids.items()}))
    write_case_csv(output/"Hope_Current_Episode_Profiles.csv", profiles, list(profiles[0]))

# Semantic representations and retrieval audit, added after qualitative coding.
# All core RQ counts still use the saved reviewed decisions. Embedding similarity
# is an exploratory retrieval aid, not evidence of an additional causal link.
import gzip
import io
import math
import os
import platform

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
EMBED_DIM = 384
EMBED_CONSTRUCTS = ("goal","pathway","barrier","agency_linked_goal","emotion")
QUERY_TEXT = {
    "goal":"An actor describes a desired future, intended outcome, or valued goal to pursue.",
    "pathway":"An actor proposes, chooses, implements, or changes a route toward a specific goal.",
    "barrier":"An obstacle, exclusion, hardship, risk, or constraint prevents pursuing a valued future.",
    "agency":"An actor expresses resolve, motivation, perceived capability, or determination to pursue a goal.",
    "emotion":"An actor describes a felt emotion associated with a goal, a barrier, a pathway, or an action."
}

def write_gzip_csv(path, rows, fields):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0,compresslevel=6) as zipped:
            with io.TextIOWrapper(zipped,encoding="utf-8",newline="") as text_stream:
                writer=csv.DictWriter(text_stream,fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)

def read_gzip_csv(path):
    if not path.is_file() and path.suffix==".gz":
        with path.with_suffix("").open(encoding="utf-8",newline="") as stream:
            yield from csv.DictReader(stream)
    else:
        with gzip.open(path,mode="rt",encoding="utf-8",newline="") as stream:
            yield from csv.DictReader(stream)

def unit_lookup(coded):
    inv={r["source_id"]:r for r in coded["inventory"]}
    human=sorted({r["interview_unit"] for r in inv.values() if r.get("interview_unit") and r["reviewed_source_format"]=="interview_or_panel" and r["review_status"] in {"reviewed","reviewed_no_eligible_emotion"}})
    by_case={}
    for row in inv.values():
        for case in listed_ids(row.get("case_ids","")):
            if row.get("interview_unit"):by_case.setdefault(case,row["interview_unit"])
    goals={r["goal_account_id"]:r for r in coded["goals"]}
    def resolve(value):
        if value in inv:return inv[value].get("interview_unit","")
        if value in human:return value
        return by_case.get(value,"")
    def path_unit(path):
        g=goals.get("::".join(path.split("::")[:2]),{})
        return resolve(g.get("episode_unit","")) or by_case.get(path.split("::")[0],"")
    return inv,human,resolve,path_unit

def public_semantic_inputs(coded):
    """Derive input labels only from the pseudonymized coding, not source text."""
    inv,human,resolve,path_unit=unit_lookup(coded)
    human_set=set(human)
    rows=[]
    original_goals={r["goal_account_id"]:r for r in coded["goals"]}
    def add(record,unit,construct,text,ids,status="Coded summary"):
        if not text or text=="[withheld]" or unit not in human_set:return
        rows.append({"semantic_record_id":record+"::"+construct,"interview_unit":unit,
                     "construct":construct,"coding_status":status,"coded_summary":text,
                     "evidence_ids":json.dumps(sorted(set(ids)),ensure_ascii=False)})
    for row in coded["reporting_goals"]:
        gid=row["goal_account_id"];unit=resolve(row["episode_unit"])
        add(gid,unit,"goal",row["goal"],json.loads(row["all_goal_evidence_ids"]))
        if row["deduplicated_configuration"] in {"B","A"}:
            agency=[tie for source_gid in json.loads(row["source_goal_accounts"])
                    for tie in json.loads(original_goals[source_gid]["ties"] or "[]")
                    if tie["type"] in {"agency_for_goal","agency_for_route"}]
            status="; ".join(sorted({tie["status"] for tie in agency})) or "Link status unestablished"
            # The label records the EXISTING link classification and status.
            # It does not substitute the goal wording for an agency quotation.
            add(gid,unit,"agency_linked_goal","Goal with coded agency link ("+status+"): "+row["goal"],
                [eid for tie in agency for eid in tie["source_element_evidence_ids"]],status)
    for row in coded["reporting_pathways"]:
        pid=row["pathway_id"];unit=resolve(row["transcript_unit"]) or path_unit(pid)
        add(pid,unit,"pathway",row["pathway"],json.loads(row["all_version_evidence_ids"]))
    mapping={r["pathway_id"]:r["reporting_pathway_id"] for r in coded["pathway_crosswalk"]}
    chains={row["pathway_id"]:row for row in coded["chains"] if row["pathway_id"]}
    seen=set()
    for pid,text in sorted(coded["integrated_barriers"].items()):
        rid=mapping.get(pid,pid);unit=path_unit(pid)
        key=(rid,text)
        if key in seen:continue
        seen.add(key)
        ids=listed_ids(chains.get(pid,{}).get("barrier_evidence_ids",""))
        add(pid,unit,"barrier",text,ids)
    for review in coded["reviews"]:
        sid=review["source_id"];unit=resolve(sid)
        for n,record in enumerate(review["records"],1):
            add(f"{sid}::EM{n:03d}",unit,"emotion",record["emotion_label"],
                record["evidence"].get("evidence_ids",[]))
    if len({r["semantic_record_id"] for r in rows})!=len(rows):raise ValueError("Duplicate semantic record")
    return sorted(rows,key=lambda r:r["semantic_record_id"])

def embedding_model(model_path):
    """Load one verified revision from local files with no API calls."""
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    os.environ["TOKENIZERS_PARALLELISM"]="false"
    import numpy as np
    import torch
    import transformers
    import sentence_transformers
    from sentence_transformers import SentenceTransformer
    torch.manual_seed(0)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    model_path=Path(model_path) if model_path else Path.home()/".cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots"/MODEL_REVISION
    if not model_path.is_dir():
        raise FileNotFoundError("The pinned local embedding model is missing. Supply the verified snapshot directory with --model-path.")
    model=SentenceTransformer(str(model_path),device="cpu",local_files_only=True)
    model.eval()
    dim=model.get_sentence_embedding_dimension()
    if dim!=EMBED_DIM or model.max_seq_length!=256:raise ValueError("Unexpected model dimensions or sequence length")
    fingerprint={str(p.relative_to(model_path)):sha256(p.read_bytes()).hexdigest() for p in sorted(model_path.rglob("*")) if p.is_file() and p.suffix in {".json",".txt",".safetensors"}}
    meta={"model":MODEL_ID,"revision":MODEL_REVISION,"files_sha256":fingerprint,"dimension":EMBED_DIM,
          "device":"cpu","max_model_tokens":256,"max_text_tokens_per_chunk":240,
          "aggregation":"Token-count weighted mean of normalized nonoverlapping chunks; L2 norm; rounded to 7 decimals",
          "python":platform.python_version(),"numpy":np.__version__,"torch":torch.__version__,"transformers":transformers.__version__,"sentence_transformers":sentence_transformers.__version__,
          "note":"Model and vector artifacts created after the qualitative coding. Numerical replay uses frozen vectors; fresh encoding can have floating-point differences across runtimes."}
    return model,meta

def encode_unique_texts(model, texts):
    """Encode every distinct nonempty text; preserve long paragraphs by chunks."""
    import numpy as np
    unique_texts=sorted({x for x in texts if x and x.strip()})
    results={}
    for start in range(0,len(unique_texts),512):
        batch=unique_texts[start:start+512]
        tokenized=model.tokenizer(batch,add_special_tokens=False,truncation=False,return_offsets_mapping=True,verbose=False)["offset_mapping"]
        chunks=[]; spans=[]
        for sentence,offsets in zip(batch,tokenized):
            a=len(chunks);weights=[]
            for i in range(0,len(offsets),240):
                part=offsets[i:i+240]
                if not part:continue
                piece=sentence[part[0][0]:part[-1][1]]
                if piece.strip():
                    chunks.append(piece);weights.append(len(part))
            spans.append((a,len(chunks),weights))
        vectors=model.encode(chunks,batch_size=64,normalize_embeddings=True,show_progress_bar=False,convert_to_numpy=True) if chunks else []
        for sentence,(lo,hi,weights) in zip(batch,spans):
            if lo==hi:continue
            v=np.average(vectors[lo:hi].astype(np.float64),axis=0,weights=weights)
            norm=np.linalg.norm(v)
            if not norm:raise ValueError("Zero embedding")
            results[sentence]=(sum(weights),[round(float(x),7) for x in v/norm])
        if start==0 or start+512>=len(unique_texts) or (start//512)%10==0:
            print(f"Encoded {min(start+512,len(unique_texts))}/{len(unique_texts)} unique texts",flush=True)
    return results

def normalized_mean(vectors):
    if not vectors:return None
    v=[math.fsum(v[j] for v in vectors)/len(vectors) for j in range(EMBED_DIM)]
    n=math.sqrt(math.fsum(x*x for x in v))
    return [round(x/n,7) for x in v] if n else None

def cosine(a,b):
    if not a or not b:return None
    numerator=math.fsum(x*y for x,y in zip(a,b))
    den=math.sqrt(math.fsum(x*x for x in a)*math.fsum(x*x for x in b))
    return round(max(-1.0,min(1.0,numerator/den)),6) if den else None

def semantic_vector_analysis(output,embeddings,inputs,human):
    stored=list(read_gzip_csv(embeddings/"coded_record_vectors.csv.gz"))
    input_by={r["semantic_record_id"]:r for r in inputs}
    if len(stored)!=len(input_by) or {r["semantic_record_id"] for r in stored}!=set(input_by):raise ValueError("Semantic input/vector roster differs.")
    groups=defaultdict(dict)
    for row in stored:
        key=row["semantic_record_id"];source=input_by[key]
        if sha256(source["coded_summary"].encode()).hexdigest()!=row["input_sha256"]:raise ValueError(f"Semantic input changed: {key}")
        vec=json.loads(row["vector"])
        if len(vec)!=EMBED_DIM or not all(math.isfinite(float(x)) for x in vec):raise ValueError("Stored vector invalid.")
        # Duplicate coded labels within an interview/construct have one weight.
        groups[source["interview_unit"],source["construct"]].setdefault(source["coded_summary"],vec)
    episode_rows=[];overall={};counts={}
    for unit in human:
        available=[]
        for construct in EMBED_CONSTRUCTS:
            items=groups[unit,construct]
            vec=normalized_mean(list(items.values()))
            episode_rows.append({"interview_unit":unit,"construct":construct,"distinct_coded_labels":len(items),
                                 "status":"available" if vec else "not_coded","vector":json.dumps(vec,separators=(",",":")) if vec else ""})
            if vec:available.append(vec)
        overall[unit]=normalized_mean(available)
        counts[unit]=len(available)
        episode_rows.append({"interview_unit":unit,"construct":"all_available_constructs","distinct_coded_labels":sum(len(groups[unit,c]) for c in EMBED_CONSTRUCTS),
                             "status":"available" if overall[unit] else "not_coded","vector":json.dumps(overall[unit],separators=(",",":")) if overall[unit] else ""})
    atomic_csv(output/"Hope_Semantic_Episode_Vectors.csv",episode_rows,["interview_unit","construct","status","distinct_coded_labels","vector"])
    edges=[];neighbors=defaultdict(list)
    for i,left in enumerate(human):
        for right in human[i+1:]:
            score=cosine(overall[left],overall[right])
            if score is None:continue
            common=sum(bool(groups[left,c]) and bool(groups[right,c]) for c in EMBED_CONSTRUCTS)
            edges.append({"left_interview":left,"right_interview":right,"cosine_similarity":f"{score:.6f}","construct_types_in_common":common})
            neighbors[left].append((score,right,common));neighbors[right].append((score,left,common))
    atomic_csv(output/"Hope_Semantic_Interview_Similarity.csv",edges,["left_interview","right_interview","cosine_similarity","construct_types_in_common"])
    ranks=[]
    for unit in human:
        for rank,(score,other,common) in enumerate(sorted(neighbors[unit],key=lambda row:(-row[0],row[1]))[:5],1):
            ranks.append({"interview_unit":unit,"neighbor_interview":other,"rank":rank,"cosine_similarity":f"{score:.6f}","construct_types_in_common":common})
    atomic_csv(output/"Hope_Semantic_Nearest_Interviews.csv",ranks,["interview_unit","neighbor_interview","rank","cosine_similarity","construct_types_in_common"])
    summary=[{"construct":c,"interviews_with_vector":sum(bool(groups[u,c]) for u in human),"interviews_in_roster":len(human),
              "coded_record_rows":sum(r["construct"]==c for r in inputs),"distinct_coded_labels":sum(len(groups[u,c]) for u in human)} for c in EMBED_CONSTRUCTS]
    summary.append({"construct":"all_available_constructs","interviews_with_vector":sum(bool(v) for v in overall.values()),"interviews_in_roster":len(human),
                    "coded_record_rows":len(inputs),"distinct_coded_labels":sum(row["distinct_coded_labels"] for row in summary)})
    atomic_csv(output/"Hope_Semantic_Vector_Coverage.csv",summary,["construct","interviews_with_vector","interviews_in_roster","coded_record_rows","distinct_coded_labels"])

def local_passage_audit(output, embeddings, coded, source_dir):
    """Reproduce retrieval against the full private paragraph index."""
    index=embeddings/"private_index"
    query_rows=list(read_gzip_csv(index/"private_query_vectors.csv.gz"))
    if {r["construct"]:r["query"] for r in query_rows}!=QUERY_TEXT:raise ValueError("The private retrieval queries differ.")
    query_vectors={r["construct"]:json.loads(r["vector"]) for r in query_rows}
    source_hashes={(r["source_id"],r["paragraph_id"]):sha256(r["text"].encode()).hexdigest()
                   for r in read_rows(source_dir/"transcript_paragraphs.csv")}
    source_rows=defaultdict(list)
    found=set()
    for row in read_gzip_csv(index/"private_paragraph_vectors.csv.gz"):
        key=(row["source_id"],row["paragraph_id"])
        if key in found or source_hashes.get(key)!=row["input_sha256"]:raise ValueError("Private paragraph vector source differs: "+str(key))
        found.add(key)
        if row["vector"]:
            vector=json.loads(row["vector"])
            if len(vector)!=EMBED_DIM or not all(math.isfinite(float(x)) for x in vector):raise ValueError("Private paragraph vector invalid.")
            source_rows[row["source_id"]].append((row["paragraph_id"],vector))
    if found!=set(source_hashes):raise ValueError("Full private paragraph vector roster differs from source text.")
    # Existing IDs distinguish a previously coded anchor from a newly retrieved
    # candidate. Similarity never promotes a candidate to an evidenced link.
    prior=defaultdict(set)
    for r in coded["construct_evidence"]:
        if str(r.get("exact_quote_verified"))!="True" or r.get("speaker_scope")=="Host context or attribution unresolved":continue
        if str(r.get("imported_speaker_label","")).lower().startswith("host"):continue
        if r.get("paragraph_id") and r.get("evidence_id"):prior[r["paragraph_id"]].add(r["evidence_id"])
    result=[];summary=[]
    for sid,items in sorted(source_rows.items()):
        for label,q in query_vectors.items():
            ranked=sorted(((cosine(v,q),pid) for pid,v in items),key=lambda r:(-r[0],r[1]))[:5]
            count=0
            for rank,(score,pid) in enumerate(ranked,1):
                previous=sorted(prior[pid])
                count+=bool(previous)
                result.append({"source_id":sid,"construct_query":label,"rank":rank,"paragraph_id":pid,
                               "cosine_similarity":f"{score:.6f}","registered_evidence_ids":json.dumps(previous),"already_registered_anchor":bool(previous)})
            summary.append({"source_id":sid,"construct_query":label,"paragraphs_indexed":len(items),"top_five_registered_anchors":count,
                            "interpretation":"Retrieval comparison only, not a coding or reliability result"})
    atomic_csv(output/"Hope_Private_Passage_Retrieval.csv",result,["source_id","construct_query","rank","paragraph_id","cosine_similarity","registered_evidence_ids"])
    atomic_csv(output/"Hope_Private_Passage_Retrieval_Coverage.csv",summary,["source_id","construct_query","paragraphs_indexed","top_five_registered_anchors"])

def run_semantic_embeddings(package,output,coded,edition,build=False,model_path=None,full_text=False):
    folder=package/"embeddings"
    if not folder.is_dir() and not build:return
    folder.mkdir(exist_ok=True)
    input_path=folder/"semantic_inputs.csv"
    if edition=="shareable_draft":
        inputs=public_semantic_inputs(coded)
        if build or not input_path.exists():
            atomic_csv(input_path,inputs,["semantic_record_id","interview_unit","construct","coding_status","coded_summary","evidence_ids"])
        elif read_rows(input_path)!=inputs:raise ValueError("Frozen semantic inputs differ from the pseudonymized coding.")
    else:
        # Local and shareable editions replay the SAME pseudonymized summaries.
        # Original transcript embeddings are optional and local-only.
        inputs=read_rows(input_path)
    if build:
        model,metadata=embedding_model(model_path)
        existing=folder/"model_manifest.json"
        if existing.exists() and read_json(existing)["files_sha256"]!=metadata["files_sha256"]:
            raise ValueError("Embedding model fingerprint differs from the pinned model.")
        vectors=encode_unique_texts(model,[r["coded_summary"] for r in inputs])
        rows=[]
        for row in inputs:
            text=row["coded_summary"];n,v=vectors[text]
            rows.append({"semantic_record_id":row["semantic_record_id"],"input_sha256":sha256(text.encode()).hexdigest(),
                         "token_count":n,"vector":json.dumps(v,separators=(",",":"))})
        write_gzip_csv(folder/"coded_record_vectors.csv.gz",rows,["semantic_record_id","input_sha256","token_count","vector"])
        (folder/"model_manifest.json").write_text(json.dumps(metadata,indent=2)+"\n")
        if full_text:
            if edition!="local":raise ValueError("Full transcript vectors are available only in the local edition.")
            source=read_rows(package/"sources/transcript_paragraphs.csv")
            vecs=encode_unique_texts(model,[r["text"] for r in source]+list(QUERY_TEXT.values()))
            def passage_rows():
                for row in source:
                    text=row["text"];result=vecs.get(text)
                    yield {"source_id":row["source_id"],"interview_unit":row["interview_unit"],"paragraph_id":row["paragraph_id"],
                           "input_sha256":sha256(text.encode()).hexdigest(),"token_count":result[0] if result else 0,"vector":json.dumps(result[1],separators=(",",":")) if result else ""}
            write_gzip_csv(folder/"private_index/private_paragraph_vectors.csv.gz",passage_rows(),["source_id","interview_unit","paragraph_id","input_sha256","token_count","vector"])
            write_gzip_csv(folder/"private_index/private_query_vectors.csv.gz",
                           [{"construct":k,"query":v,"vector":json.dumps(vecs[v][1],separators=(",",":"))} for k,v in QUERY_TEXT.items()],
                           ["construct","query","vector"])
    _,human,_,_=unit_lookup(coded)
    if (folder/"coded_record_vectors.csv.gz").exists() or (folder/"coded_record_vectors.csv").exists():
        semantic_vector_analysis(output,folder,inputs,human)
    if edition=="local" and (folder/"private_index/private_paragraph_vectors.csv.gz").exists():
        local_passage_audit(output,folder,coded,package/"sources")


# Manuscript-cohort analysis, included in the single-file reproduction workflow.
MANUSCRIPT_PURPOSES = {
    "M": "Maintain or restore a valued condition",
    "X": "Open a new possibility",
    "B": "Maintain or restore and open a new possibility",
}
MANUSCRIPT_ROLES = {
    "provider_both": "Both goal framing and pathway selection on provider or advocate side",
    "own_both": "Focal person or venture defines and selects its own pursuit",
    "affected_both_relayed": "Affected party defines and selects its own pursuit, as relayed",
    "shared_choice": "Shared route choice or design, including offer and acceptance",
    "separate_actors": "Goal defined by affected party, pathway selected by provider",
    "other_mixed": "Other mixed role arrangement",
    "unresolved": "Pathway selection unestablished or hypothetical",
}
MANUSCRIPT_OUTCOMES = {
    "O": "Offer or expected benefit",
    "A": "Access or participation",
    "R": "Specific reported consequence",
    "M": "Shortfall or trade-off",
    "N": "Outcome unspecified",
}

def manuscript_role(row):
    g, c = row["goal_code"], row["choice_code"]
    if c in {"L", "H", "U"} or g == "U":
        return "unresolved"
    if (g, c) == ("V", "V"):
        return "provider_both"
    if (g, c) == ("S", "S"):
        return "own_both"
    if (g, c) == ("B", "B"):
        return "affected_both_relayed"
    if c == "J":
        return "shared_choice"
    if (g, c) == ("B", "V"):
        return "separate_actors"
    return "other_mixed"

def manuscript_csv(path, rows):
    if not rows:
        raise ValueError(f"Empty manuscript result: {path}")
    atomic_csv(path, rows, list(rows[0]))

def manuscript_cluster_interval(rows, mode):
    from random import Random
    groups = defaultdict(list)
    for r in rows:
        groups[r["interview_unit"]].append(r)
    ordered = list(groups) if mode == "purpose" else sorted(groups)
    counts = []
    for key in ordered:
        group = groups[key]
        if mode == "outcome":
            own = [r for r in group if r["role_pattern_code"] == "own_both"]
            provider = [r for r in group if r["role_pattern_code"] == "provider_both"]
            counts.append((sum(r["outcome_code"] == "R" for r in own), len(own),
                           sum(r["outcome_code"] == "R" for r in provider), len(provider)))
        elif mode == "purpose":
            counts.append((sum(r["purpose_code"] in {"X", "B"} for r in group), len(group)))
        else:
            counts.append((sum(r["role_pattern_code"] == "provider_both" for r in group), len(group)))
    rng = Random(20261217)
    estimates = []
    for _ in range(20000):
        totals = tuple(map(sum, zip(*rng.choices(counts, k=len(counts)))))
        if mode == "outcome":
            rn, rd, pn, pd = totals
            if rd and pd:
                estimates.append(100 * (rn / rd - pn / pd))
        else:
            n, d = totals
            estimates.append(n / d)
    estimates.sort()
    n = len(estimates)
    upper_index = int(.975 * n) - (mode == "purpose")
    return estimates[int(.025 * n)], estimates[upper_index], n

def reproduce_manuscript(package, output, coded):
    """Rebuild the five manuscript tables and supporting evidence/cluster statistics."""
    input_path = package / "coding/manuscript_pathway_decisions.csv"
    if not input_path.exists():
        return
    rows = read_rows(input_path)
    mentions = read_rows(package / "coding/manuscript_emotion_mentions.csv")
    directions = read_rows(package / "coding/manuscript_emotion_directions.csv")
    inventory = {r["source_id"]: r for r in coded["inventory"]}
    cohort = {r["pathway_id"]: r for r in coded["reporting_pathways"]
              if r["stratum_code"] == "E" and
              inventory.get(r["transcript_unit"], {}).get("reviewed_source_format") == "interview_or_panel"}
    assert len(rows) == len({r["pathway_id"] for r in rows}) == len(cohort) == 199
    assert set(cohort) == {r["pathway_id"] for r in rows}
    units = {r["interview_unit"] for r in rows}
    assert len(units) == 83
    routes = {r["pathway_id"]: r for r in rows}
    for r in rows:
        source = cohort[r["pathway_id"]]
        assert r["interview_unit"] == inventory[source["transcript_unit"]]["interview_unit"]
        assert r["outcome_code"] == source["prior_rq3_outcome_code"]
        assert r["burden_side_recorded"] == source["burden_side_recorded"]
        assert r["relief_code"] == source["relief_code"]
        r["role_pattern_code"] = manuscript_role(r)
        r["purpose"] = MANUSCRIPT_PURPOSES[r["purpose_code"]]
        r["role_pattern"] = MANUSCRIPT_ROLES[r["role_pattern_code"]]
        r["outcome"] = MANUSCRIPT_OUTCOMES[r["outcome_code"]]
    linked = {r["reporting_pathway_id"] for r in mentions}
    incoming = {r["reporting_pathway_id"] for r in directions if r["direction"] == "target_to_emotion"}
    outgoing = {r["reporting_pathway_id"] for r in directions if r["direction"] == "emotion_to_target"}
    assert linked <= routes.keys() and incoming | outgoing <= linked
    assert all(r["support"] == "explicit_attribution" for r in directions)
    for r in mentions + directions:
        assert r["reporting_interview_unit"] == routes[r["reporting_pathway_id"]]["interview_unit"]
    for r in rows:
        pid = r["pathway_id"]
        r["linked_emotion"] = int(pid in linked)
        r["barrier_or_pathway_to_emotion"] = int(pid in incoming)
        r["emotion_to_goal_pathway_or_action"] = int(pid in outgoing)
    def count(field, code):
        return sum(r[field] == code for r in rows)
    def distribution(labels, field, col):
        result = [{col: label, "Pathways (n)": count(field, code),
                   "Share (%)": f"{100 * count(field, code) / len(rows):.1f}"}
                  for code, label in labels.items() if count(field, code)]
        return result + [{col: "Total", "Pathways (n)": len(rows), "Share (%)": "100.0"}]
    manuscript_csv(output / "manuscript_table1_future_purpose.csv",
                   distribution(MANUSCRIPT_PURPOSES, "purpose_code", "Valued-future purpose"))
    manuscript_csv(output / "manuscript_table2_actor_roles.csv",
                   distribution(MANUSCRIPT_ROLES, "role_pattern_code", "Goal and pathway role arrangement"))
    short_labels = {
        "provider_both": "Provider/advocate side",
        "own_both": "Focal person or venture, own pursuit",
        "affected_both_relayed": "Affected-party own pursuit, relayed",
        "shared_choice": "Shared choice or design",
        "separate_actors": "Affected-party goal, provider choice",
        "unresolved": "Choice unestablished or hypothetical",
        "other_mixed": "Other mixed role arrangement",
    }
    outcome_headings = {"O": "Offer / expected", "A": "Access / uptake",
                        "R": "Specific consequence", "M": "Shortfall / trade-off", "N": "Unclear"}
    outcome_rows = []
    for code, label in short_labels.items():
        selected = [r for r in rows if r["role_pattern_code"] == code]
        if selected:
            cnt = Counter(r["outcome_code"] for r in selected)
            outcome_rows.append({"Role arrangement": label, **{label: cnt[k] for k, label in outcome_headings.items()}, "Total": len(selected)})
    outcome_rows.append({"Role arrangement": "Total", **{label: count("outcome_code", k) for k, label in outcome_headings.items()}, "Total": len(rows)})
    manuscript_csv(output / "manuscript_table3_outcomes_by_roles.csv", outcome_rows)
    burden = {x: x for x in ("Provider or partner only", "Both sides", "Beneficiary only", "Unestablished")}
    manuscript_csv(output / "manuscript_table4_burden_allocation.csv", distribution(burden, "burden_side_recorded", "Recorded burden side"))
    emotion_groups = [
        ("Pathway-linked emotion unestablished", set(routes) - linked),
        ("Linked emotion with direction unestablished", linked - (incoming | outgoing)),
        ("Barrier or pathway to emotion only", incoming - outgoing),
        ("Emotion to goal, pathway or action only", outgoing - incoming),
        ("Both directions recorded", incoming & outgoing),
    ]
    emotion_rows = [{"Pathway-level evidence": label, "Pathways (n)": len(ids),
                     "Share (%)": f"{100 * len(ids) / len(rows):.1f}"}
                    for label, ids in emotion_groups]
    emotion_rows.append({"Pathway-level evidence": "Total", "Pathways (n)": len(rows), "Share (%)": "100.0"})
    assert sum(len(ids) for _, ids in emotion_groups) == len(rows)
    manuscript_csv(output / "manuscript_table5_emotion_directions.csv", emotion_rows)
    manuscript_csv(output / "manuscript_pathway_evidence_register.csv", rows)
    manuscript_csv(output / "manuscript_linked_emotion_evidence.csv", mentions)
    manuscript_csv(output / "manuscript_directional_emotion_evidence.csv", directions)
    target_groups = defaultdict(set)
    voice_groups = defaultdict(set)
    for r in directions:
        target_groups[r["direction"], r["target"]].add(r["reporting_pathway_id"])
        voice_groups[r["direction"], r["voice"]].add(r["reporting_pathway_id"])
    manuscript_csv(output / "manuscript_emotion_targets.csv", [
        {"direction": k[0], "target": k[1], "pathways": len(v),
         "interview_units": len({routes[x]["interview_unit"] for x in v})}
        for k, v in sorted(target_groups.items())])
    manuscript_csv(output / "manuscript_emotion_voice.csv", [
        {"direction": k[0], "voice": k[1], "pathways": len(v),
         "interview_units": len({routes[x]["interview_unit"] for x in v})}
        for k, v in sorted(voice_groups.items())])
    own = [r for r in rows if r["role_pattern_code"] == "own_both"]
    provider = [r for r in rows if r["role_pattern_code"] == "provider_both"]
    rn, pn = sum(r["outcome_code"] == "R" for r in own), sum(r["outcome_code"] == "R" for r in provider)
    expansion = sum(r["purpose_code"] in {"B", "X"} for r in rows)
    summary = [
        ("pathway_cohort", len(rows), len(rows)),
        ("interview_units", len(units), len(units)),
        ("new_possibility_including_both", expansion, len(rows)),
        ("provider_goal_and_choice", len(provider), len(rows)),
        ("provider_affected_action_reported", sum(r["action_code"] in {"F","C","R"} for r in provider), len(provider)),
        ("own_specific_consequence", rn, len(own)),
        ("provider_specific_consequence", pn, len(provider)),
        ("specific_burden_relief_delivered", count("relief_code", "DELIVERED"), len(rows)),
        ("linked_emotion", len(linked), len(rows)),
        ("directional_emotion", len(incoming | outgoing), len(rows)),
        ("barrier_or_pathway_to_emotion", len(incoming), len(rows)),
        ("emotion_to_goal_pathway_or_action", len(outgoing), len(rows)),
        ("both_emotion_directions", len(incoming & outgoing), len(rows)),
        ("directional_emotion_interview_units", len({routes[x]["interview_unit"] for x in incoming | outgoing}), len(units)),
    ]
    manuscript_csv(output / "manuscript_headline_counts.csv", [
        {"measure": label, "count": n, "denominator": d, "percent": f"{100*n/d:.4f}", "status": "Provisional"}
        for label,n,d in summary])
    statistics = []
    for mode, observation in [("purpose", expansion/len(rows)), ("role", len(provider)/len(rows)),
                              ("outcome", 100*(rn/len(own)-pn/len(provider)))]:
        lower, upper, valid = manuscript_cluster_interval(rows, mode)
        statistics.append({"measure": mode, "observed": observation, "lower": lower, "upper": upper,
                           "units": "percentage points" if mode == "outcome" else "proportion",
                           "interview_clusters": len(units), "replications": 20000,
                           "valid": valid, "seed": 20261217, "status": "Provisional"})
    manuscript_csv(output / "manuscript_interview_cluster_sensitivity.csv", statistics)
    # Audit exact identifiers against the base tables rebuilt before this analysis.
    used = set()
    for record in rows + mentions + directions:
        for key, value in record.items():
            if key.endswith("evidence_ids") and value:
                used.update(json.loads(value))
            elif key.endswith("paragraph_id") and value:
                used.add(value)
    known = set()
    import re
    for path in sorted(output.glob("*.csv")):
        if path.name.startswith("manuscript_"):
            continue
        for base_record in read_rows(path):
            for key, value in base_record.items():
                if not value or not isinstance(value, str) or not ("evidence_id" in key or key.endswith("paragraph_id")):
                    continue
                try:
                    tokens = json.loads(value) if value.startswith("[") else re.split(r"\s*[;|]\s*", value)
                except ValueError:
                    continue
                if isinstance(tokens, list):
                    known.update(item for item in tokens if isinstance(item, str))
    # Legacy references remain visible, even when the base release has no matching record.
    if known:
        manuscript_csv(output / "manuscript_evidence_reference_audit.csv", [
            {"evidence_id_or_locator": identifier,
             "base_register_status": "Present" if identifier in known else "Legacy reference not located in base register"}
            for identifier in sorted(used)])

    counts = Counter((r["purpose_code"], r["role_pattern_code"], r["outcome_code"]) for r in rows)
    manuscript_csv(output / "manuscript_integrated_three_way_counts.csv", [
        {"purpose_code": a, "role_pattern_code": b, "outcome_code": c, "pathways": n}
        for (a,b,c),n in sorted(counts.items())])


def main():
    ap=argparse.ArgumentParser(description="Reproduce Hope coding tables and semantic embedding analyses offline.")
    ap.add_argument("--package",type=Path,default=Path(__file__).resolve().parent,help="Directory containing coding and, for the local edition, sources.")
    ap.add_argument("--output",type=Path,default=None,help="Destination for regenerated tables. Defaults to package/rebuilt.")
    ap.add_argument("--build-embeddings",action="store_true",help="Encode the semantic inputs with the pinned local sentence transformer.")
    ap.add_argument("--model-path",type=Path,help="Local path to the pinned model snapshot.")
    ap.add_argument("--full-transcript-index",action="store_true",help="Local edition only: build a private semantic index of every transcript paragraph.")
    args=ap.parse_args()
    package=args.package; output=args.output or package/"rebuilt"
    coding=package/"coding"; sources=package/"sources"
    output.mkdir(parents=True,exist_ok=True)
    metadata=read_json(coding/"edition.json")
    edition=metadata["edition"]
    coded=read_json(coding/"hope_coded_snapshot.json")
    paragraphs=validate_transcript_table(coded,sources) if edition=="local" else None
    workbook=rebuild_core(coded, output, sources/"episodes" if edition=="local" else None, metadata["supplement_table_labels"])
    episode_profiles(output,coded)
    if edition=="local":
        global PRIMARY_CLEAR, PROVIDER_NAMES, PROVIDER_CHECKS
        labels=read_json(coding/"emotion_review_labels.json")
        PRIMARY_CLEAR=labels["primary_clear"]; PROVIDER_NAMES=labels["provider_names"]; PROVIDER_CHECKS=labels["provider_checks"]
        cases=read_json(coding/"Hope_Case_Study_Crosswalk_Decisions.json")
        case_rows,case_sources,case_evidence=compile_crosswalk(output,sources/"episodes",sources/"cases",cases,paragraphs)
        seq_rows=link_evidence(output,read_json(coding/"Hope_Emotion_Sequence_Decisions.json"),paragraphs)
        actions=action_review(seq_rows,read_json(coding/"Hope_Emotion_Action_Decisions.json"),paragraphs)
        providers=provider_review(output,coding/"Hope_Provider_Emotion_Decisions.tsv",paragraphs)
        follow=followthrough_review(output,providers,read_json(coding/"Hope_Beneficiary_Followthrough_Decisions.json"),paragraphs)
    elif edition=="shareable_draft":
        # Redacted, adjudicated source records are the equivalent inputs in
        # the shareable edition; suppressed text is verified only locally.
        bundle=read_json(coding/"pseudonymized_case_and_emotion_records.json")
        cases=bundle["cases"];case_rows=bundle["case_rows"];case_sources=bundle["case_sources"];case_evidence=bundle["case_evidence"]
        seq_rows=bundle["sequence_rows"];actions=bundle["actions"];providers=bundle["providers"];follow=bundle["followthrough"]
    else:raise ValueError("Unknown data edition.")
    if edition=="local":
        records={"cases":cases,"case_rows":case_rows,"case_sources":case_sources,"case_evidence":case_evidence,
                 "sequence_rows":seq_rows,"actions":actions,"providers":providers,"followthrough":follow}
        (output/"private_case_and_emotion_records.json").write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n")
    case_files={"Hope_Case_Study_Crosswalk.csv":(case_rows,FIELDS,"Case crosswalk"),
                "Hope_Case_Study_Source_Register.csv":(case_sources,list(case_sources[0]),"Case source register"),
                "Hope_Case_Study_Evidence_Index.csv":(case_evidence,list(case_evidence[0]),"Case evidence index")}
    for name,(rows,fields,title) in case_files.items():write_case_csv(output/name,rows,fields)
    summary=summarize(case_rows,cases["cases"])
    (output/"Hope_Case_Study_Crosswalk_Summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    seq_files={"Hope_Emotion_Sequence_Review.csv":(seq_rows,None,"Emotion sequence"),
               "Hope_Emotion_Action_Review.csv":(actions,ACTION_FIELDS,"Emotion action"),
               "Hope_Provider_Emotion_Review.csv":(providers,PROVIDER_FIELDS,"Provider response"),
               "Hope_Beneficiary_Followthrough_Review.csv":(follow,FOLLOWTHROUGH_FIELDS,"Followthrough")}
    for name,(rows,fields,title) in seq_files.items():write_sequence_csv(output/name,rows,fields)
    summary_rows=[
        {"analysis":"Same-route sequence","category":key,"count":n,"denominator":len(seq_rows)}
        for key,n in sorted(Counter(r["status"] for r in seq_rows).items())]
    summary_rows.extend({"analysis":"Provider response","category":key,"count":n,"denominator":len(providers)}
                        for key,n in sorted(Counter(r["disposition"] for r in providers).items()))
    summary_rows.extend({"analysis":"Action effect","category":key,"count":n,"denominator":len(actions)}
                        for key,n in sorted(Counter(r["effect"] for r in actions).items()))
    write_case_csv(output/"Hope_Emotion_Sequence_Counts.csv",summary_rows,list(summary_rows[0]))
    write_workbook(output,{**{k:v[2] for k,v in case_files.items()},
                           **{k:v[2] for k,v in seq_files.items()},
                           "Hope_Emotion_Sequence_Counts.csv":"Sequence counts",
                           "Hope_Current_Episode_Profiles.csv":"Episode profiles"},"Hope_Case_and_Emotion_Provisional.xlsx")
    write_case_csv(output/"Hope_Coding_Codebook.csv",read_json(coding/"codebook.json"),["field","code","meaning"])
    run_semantic_embeddings(package,output,coded,edition,args.build_embeddings,args.model_path,args.full_transcript_index)
    reproduce_manuscript(package,output,coded)
    manifest=[{"filename":p.name,"sha256":sha256(p.read_bytes()).hexdigest()}
              for p in sorted(output.iterdir()) if p.is_file() and p.name!="hope_rebuild_checksums.csv"]
    atomic_csv(output/"hope_rebuild_checksums.csv",manifest,["filename","sha256"])
    print(f"Rebuilt {len(manifest)} data files from {edition} inputs. Outputs: {output}")
if __name__=="__main__":
    main()
