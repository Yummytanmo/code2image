"""Fixed panel for offline tests. This substitutes for phases 1 and 2 only."""
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

work = Path(sys.argv[1])
out = Path(__file__).resolve().parent
labels = ["AI Scientist", "Research paper", "AI Reviewer"]
summary = (out / "figure_summary.md").read_text().strip()
if sys.argv[2] == 'prepare':
    work.mkdir(parents=True, exist_ok=True)
    (work / "figure.json").write_text(json.dumps({
        "layout": "row", "placement": "half-width", "figure_caption": summary,
        "panels": [{"id": "method", "title": "Method", "short_caption": summary,
                    "drawio_prompt": summary}]}))
    (work / "method.plan.md").write_text(summary)
    (work / "figure_summary.md").write_text(summary)
    checks = [{"question": "Does an arrow connect AI Scientist to Research paper?", "expected_answer": "yes"},
              {"question": "Is AI Reviewer left of AI Scientist?", "expected_answer": "no"}]
    (work / "unit_test_inspections_method.jsonl").write_text("".join(json.dumps(c)+"\n" for c in checks))
    params = {"page_w": 2000, "page_h": 1104, "y": 452}
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for i, label in enumerate(labels):
        params[f'x{i}'] = 80 + 690*i
        cells.append(f'<mxCell id="node{i}" value="{label}" vertex="1" parent="1" style="rounded=1;fillColor=#EAF3FA;strokeColor=#255F80;fontSize=46;"><mxGeometry x="{{x{i}}}" y="{{y}}" width="460" height="200" as="geometry"/></mxCell>')
        if i:
            cells.append(f'<mxCell id="link{i}" edge="1" parent="1" source="node{i-1}" target="node{i}" style="endArrow=block;strokeWidth=5;"><mxGeometry relative="1" as="geometry"/></mxCell>')
    (work / 'method.drawio.template').write_text('<mxfile><diagram><mxGraphModel><root>\n' + '\n'.join(cells) + '\n</root></mxGraphModel></diagram></mxfile>')
    (work / 'generate_method.py').write_text('params = ' + repr(params) + '\n')
else:
    # Independent geometry preview for Python --dry-run; no draw.io export here.
    root = ET.parse(out / 'full_figure.drawio').find('.//mxGraphModel')
    vertices = root.findall('.//mxCell[@vertex="1"]')
    edges = root.findall('.//mxCell[@edge="1"]')
    assert [v.get('value') for v in vertices] == labels
    assert [(e.get('source'), e.get('target')) for e in edges] == [('method__node0','method__node1'), ('method__node1','method__node2')]
    image = Image.new('RGB', (int(root.get('pageWidth')), int(root.get('pageHeight'))), 'white')
    canvas = ImageDraw.Draw(image)
    import matplotlib
    font = ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans.ttf"), 46)
    boxes = {}
    for v in vertices:
        g = v.find("mxGeometry")
        x, y, w, h = [int(g.get(k)) for k in ("x", "y", "width", "height")]
        assert 0 <= x < x+w <= image.width and 0 <= y < y+h <= image.height
        boxes[v.get("id")] = x, x+w, y+h//2
        canvas.rounded_rectangle((x,y,x+w,y+h), radius=25, fill="#EAF3FA", outline="#255F80", width=4)
        canvas.text((x+w//2,y+h//2),v.get('value'),font=font,anchor='mm',fill='#10283D')
    for e in edges:
        _, start, y = boxes[e.get('source')]
        end, _, yy = boxes[e.get('target')]
        assert start < end and y == yy
        canvas.line((start,y,end,y), fill='#255F80', width=5)
        canvas.polygon([(end,y),(end-30,y-14),(end-30,y+14)], fill='#255F80')
    image.save(out / 'fixture-preview.png')
    # Simulate the separate panel export at --scale 2 -b 10 for the inspect prompt.
    body = image.crop((24, 24, image.width-24, image.height-24)).resize((4000,2208))
    panel = Image.new("RGB", (4020,2228), "white")
    panel.paste(body, (10, 10))
    panel.save(work / 'method.png')
    image.save(work / 'full_figure.png')
    (work / 'full_figure.drawio').write_bytes((out / 'full_figure.drawio').read_bytes())
    print(f"Verified 3 nodes, 2 directed edges, canvas {image.size}. Preview via Pillow, no model.")
