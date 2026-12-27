"""离线回放 VISTA 的 FSM 示例，使用固定结构和布局建议，不调用模型。"""

from collections import Counter
from contextlib import chdir
from itertools import combinations
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET


BASE = Path(__file__).resolve().parent
REPO = BASE / "agents" / "Vista"
OUT = BASE / "results" / "agents" / "vista"
PROMPT = REPO / "prompts" / "example_prompt_fsm.md"
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO))
from vista.core.pipeline import run_pipeline


def verify(xml: str) -> dict:
    # 直接从原题提取期望集合，避免用自写的结构 JSON 自证正确。
    prompt = PROMPT.read_text(encoding="utf-8")
    states = re.search(r"^All nodes: (.+)$", prompt, re.M).group(1).split(", ")
    transitions = re.findall(r"^- (S\d+) -> (S\d+) \(([01])(?:, [^)]+)?\)$", prompt, re.M)
    if len(states) != 33 or len(transitions) != 34:
        raise ValueError("VISTA 示例题格式或规模已变更")

    model = ET.fromstring(xml).find("diagram/mxGraphModel")
    cells = model.findall("root/mxCell")
    if len({cell.attrib["id"] for cell in cells}) != len(cells):
        raise ValueError("重复的 draw.io 单元格 ID")
    nodes, boxes, edges = {}, {}, []
    for cell in cells:
        if cell.get("vertex") != "1" or cell.get("id") == "diagram_title":
            continue
        label = cell.attrib["value"]
        nodes[cell.attrib["id"]] = label
        geom = cell.find("mxGeometry")
        x, y, w, h = (float(geom.attrib[k]) for k in ("x", "y", "width", "height"))
        if not (0 <= x < x+w <= float(model.get("pageWidth"))
                and 0 <= y < y+h <= float(model.get("pageHeight"))):
            raise ValueError(f"状态框越界或尺寸错误 {label}")
        boxes[label] = x, y, x+w, y+h
    if Counter(nodes.values()) != Counter(states):
        raise ValueError(f"节点不匹配 {nodes}")
    for (a, (x1, y1, x2, y2)), (b, (u1, v1, u2, v2)) in combinations(boxes.items(), 2):
        if x1 < u2 and u1 < x2 and y1 < v2 and v1 < y2:
            raise ValueError(f"状态框重叠 {a} 和 {b}")

    for cell in cells:
        if cell.get("edge") != "1":
            continue
        style = dict(s.split("=", 1) for s in cell.attrib["style"].split(";") if "=" in s)
        if style.get("startArrow") != "none" or style.get("endArrow") in ("none", None):
            raise ValueError(f"非单向转移 {cell.attrib['id']}")
        edges.append((nodes[cell.attrib["source"]], nodes[cell.attrib["target"]], cell.attrib["value"]))
    expected, actual = Counter(transitions), Counter(edges)
    if expected != actual:
        raise ValueError(f"缺失 {expected - actual}，多出 {actual - expected}")
    return {
        "mode": "offline_fixed_structure_and_grid_plan",
        "prompt": PROMPT.relative_to(BASE).as_posix(),
        "states": len(nodes),
        "directed_labeled_transitions": len(edges),
        "transition_labels": dict(sorted(Counter(t for _, _, t in edges).items())),
        "self_loops": {a: t for a, b, t in edges if a == b},
        "feedback_S24_to_S28_label_1": actual[("S24", "S28", "1")] == 1,
        "states_and_transitions_match_prompt": True,
        "state_boxes_within_page": True,
        "overlapping_state_box_pairs": 0,
    }


def main():
    # VISTA 调试模式跳过两次 LLM 请求。关闭 PNG 导出也会关闭 VLM 检查。
    with TemporaryDirectory(dir=OUT) as tmp, chdir(tmp):
        config_path = Path(tmp) / "vista.config.json"
        config_path.write_text('{"export":{"enable_png":false}}', encoding="utf-8")
        os.environ["VISTA_CONFIG"] = str(config_path)
        result = run_pipeline(
            prompt_path=str(PROMPT),
            output_dir=tmp,
            structure_path=str(OUT / "structure.json"),
            grid_plan_path=str(OUT / "grid_plan.json"),
        )
        if not result.success:
            raise RuntimeError("VISTA 调试流程失败")
        run_dir = Path(result.run_dir)
        xml = (run_dir / "4.diagram.drawio").read_text(encoding="utf-8")
        report = verify(xml)
        plan = json.loads((run_dir / "2.grid_plan.json").read_text(encoding="utf-8"))
        report["resolved_grid"] = plan["containers"]["0"]["grid"]
    (OUT / "fsm.drawio").write_text(xml, encoding="utf-8")
    summary = json.dumps(report, ensure_ascii=False, indent=2)
    (OUT / "verification.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
