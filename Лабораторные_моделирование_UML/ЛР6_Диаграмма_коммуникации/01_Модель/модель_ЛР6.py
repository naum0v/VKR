"""Добавление второго представления к взаимодействиям модели ЛР5."""
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import cairosvg

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parent
PRIOR = next(ROOT.glob("ЛР5*/01*"))
TOOLS = ROOT / "_инструменты"
sys.path.extend([str(PRIOR), str(TOOLS)])
import comm_render
import staruml_mdj as mdj
from communication import Comm
from sequence import Lifeline, Message, SORT6
from staruml_xpd import Obj


def nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from nodes(item)
    elif isinstance(value, dict):
        if "_id" in value:
            yield value
        for item in value.values():
            yield from nodes(item)


uri = "http://www.plasticsoftware.com/products/plastic"
ET.register_namespace("XPD", uri)
tag = "{"+uri+"}"
tree = ET.parse(next(PRIOR.glob("*.uml")))
project = json.loads(next(PRIOR.glob("*.mdj")).read_text(encoding="utf-8-sig"))
ids = {n["_id"]: n for n in nodes(project)}
def resolve(ref):
    return ids[ref["$ref"]]
def name(el):
    return el.findtext(tag+"ATTR[@name='Name']")
def children(el, typ):
    return el.findall(tag+"OBJ[@type='"+typ+"']")
def slot(el, prop):
    count = el.find(tag+"ATTR[@name='#"+prop+"']")
    if count is None:
        count = ET.SubElement(el, tag+"ATTR", name="#"+prop, type="integer")
    i = int(count.text or 0)
    count.text = str(i+1)
    return f"{prop}[{i}]"
def stub(el):
    obj = Obj(el.get("type"))
    obj.guid = el.get("guid")
    return obj
def append_obj(el,prop,obj):
    parts=[]
    obj.write(parts,slot(el,prop))
    el.append(ET.fromstring('<root xmlns:XPD="'+uri+'">'+"".join(parts)+'</root>')[0])
def append_refs(el,prop,targets):
    for target in targets:
        ET.SubElement(el,tag+"REF",name=slot(el,prop)).text=target.guid

def qualifier(rules: tuple[tuple[str, str], ...]) -> str:
    return " ".join(("*" if kind == "loop" else "") + f"[{guard}]" for kind, guard in rules)


def rules_by_element(diagram: dict) -> dict[str, tuple[tuple[str, str], ...]]:
    """Связывает сообщение или ref с операндами рамок по их положению на SD."""
    bands = []
    anchors = {}
    for view in diagram["ownedViews"]:
        kind = view["_type"]
        model_id = view["model"]["$ref"]
        if kind == "UMLCombinedFragmentView":
            operator = resolve(view["model"])["interactionOperator"]
            compartment = resolve(view["operandCompartment"])
            for operand in compartment["subViews"]:
                guard = resolve(operand["model"]).get("guard")
                if guard:
                    bands.append((operand["top"], operand["top"]+operand["height"], operator, guard))
        elif kind == "UMLSeqMessageView":
            anchors[model_id] = float(view["points"].split(";",1)[0].split(":")[1])
        elif kind == "UMLInteractionUseView":
            anchors[model_id] = view["top"]+view["height"]/2
    bands.sort(key=lambda band: (band[0], -band[1]))
    return {key:tuple((op, guard) for start, end, op, guard in bands if start <= y < end)
            for key, y in anchors.items()}


legacy = {name(e):e for e in tree.iter(tag+"OBJ") if e.get("type")=="UMLCollaborationInstanceSet"}
sequence_diagrams = sorted((n for n in ids.values() if n["_type"]=="UMLSequenceDiagram" and n["name"].startswith("SD")),key=lambda n:n["name"])
figures = LAB/"03_Изображения"
report = LAB/"04_Отчёт"
docs = LAB/"02_Документирование"
for folder in (figures/"SVG",figures/"PNG",report,docs):
    folder.mkdir(parents=True,exist_ok=True)
blocks=[]
def block(kind,text):
    blocks.append(dict(type=kind,text=text))
block("h1","1 Тема")
block("p","Диаграмма коммуникации. Тема ВКР — «Разработка программного обеспечения для оценки подлинности автозапчастей на основе методов нейросетевого анализа».")
block("h1","2 Задание")
block("p","Построить диаграммы коммуникации по сценариям ЛР5. Для каждого взаимодействия показать его участников, связи между ними, направления и порядок сообщений. Описать связи и сообщения, включить изображения диаграмм в отчёт.")
block("h1","3 Диаграммы коммуникации")
block("p","Каждая схема соответствует одноимённому взаимодействию ЛР5. Линия соединяет участников, которые обмениваются сообщениями. Стрелка задаёт направление передачи, номер указывает место сообщения в сценарии. Условия в квадратных скобках перенесены из диаграмм последовательности. Звёздочка перед условием обозначает повторение группы сообщений.")
notes=[]
tables=[]
for i,sd in enumerate(sequence_diagrams,1):
    inter=resolve(sd["_parent"])
    sequence_rules=rules_by_element(sd)
    lfs={lf["_id"]:lf for lf in inter["participants"]}
    roles={k:resolve(lf["represent"]) for k,lf in lfs.items()}
    it=SimpleNamespace(key=i,order=list(lfs),lls={},msgs=[],mdj6=(inter,lfs,roles))
    for v in sd["ownedViews"]:
        if v["_type"]!="UMLSeqLifelineView":
            continue
        lf=resolve(v["model"])
        k=lf["_id"]
        cls=resolve(roles[k]["type"])
        ll=Lifeline(k,actor=k if cls["_type"]=="UMLActor" else None,name=lf["name"],doc=lf["documentation"])
        ll.type_name=cls["name"]
        ll.stereo=lf.get("stereotype","")
        ll.w=v["width"]
        it.lls[k]=ll
    for no,obj in enumerate(inter["messages"],1):
        kind=next(k for k,v in SORT6.items() if v==obj["messageSort"])
        m=Message(kind,obj["source"]["$ref"],obj["target"]["$ref"],op=obj["name"],text=obj["name"],doc=obj["documentation"])
        if kind=="call":
            op=resolve(obj["signature"])
            m.params=[p["name"] for p in op.get("parameters",[]) if p.get("name")]
        m.obj6=obj
        m.no=no
        it.msgs.append(m)
    cis = legacy[inter["name"]]
    iis, = children(cis, "UMLInteractionInstanceSet")
    xpd_messages = children(iis, "UMLStimulus")
    for message, stimulus in zip(it.msgs, xpd_messages, strict=True):
        rules = sequence_rules.get(message.obj6["_id"], ())
        message.qualifier = qualifier(rules)
        if message.qualifier:
            message.obj6["sequenceNumber"] = f"{message.no} {message.qualifier}"
            branch = " и ".join(guard for operator, guard in rules if operator != "loop")
            iteration = " и ".join(guard for operator, guard in rules if operator == "loop")
            for key, value in (("Branch", branch), ("Iteration", iteration)):
                if value:
                    ET.SubElement(stimulus, tag+"ATTR", name=key, type="string").text = value
    if any(message.qualifier for message in it.msgs):
        for message in it.msgs:
            message.obj6.setdefault("sequenceNumber", str(message.no))
    title=f"К{i:02d} – "+inter["name"]
    comm=Comm(it,title,inter["documentation"])
    comm.mdj(mdj)
    cis=legacy[inter["name"]]
    iis,=children(cis,"UMLInteractionInstanceSet")
    objs=dict(zip(it.order,children(cis,"UMLObject"),strict=True))
    stimuli=dict(zip(map(id,it.msgs),xpd_messages,strict=True))
    object_views={k:[] for k in objs}
    message_views={k:[] for k in stimuli}
    diagram,links,by_message,ends=comm.xpd(stub(cis),stub(iis),{k:stub(v) for k,v in objs.items()},{k:stub(v) for k,v in stimuli.items()},object_views,message_views)
    append_obj(iis,"OwnedDiagrams",diagram)
    for link in links:
        append_obj(cis,"ParticipatingLinks",link)
    for k,el in objs.items():
        append_refs(el,"Views",object_views[k])
        append_refs(el,"LinkEnds",ends[k])
    for k,el in stimuli.items():
        append_refs(el,"Views",message_views[k])
        ET.SubElement(el,tag+"REF",name="CommunicationLink").text=by_message[k].guid
    dg=inter["ownedElements"][-1]
    ids.update({n["_id"]:n for n in nodes(dg)})
    for role in roles.values():
        ids.update({n["_id"]:n for n in nodes(role)})
    svg=comm_render.render(dg,ids)
    print(title,comm_render.check(dg,ids),flush=True)
    stem=f"K{i:02d}"
    (figures/"SVG"/(stem+".svg")).write_text(svg,encoding="utf-8")
    cairosvg.svg2png(bytestring=svg.encode(),write_to=str(figures/"PNG"/(stem+".png")),scale=2)
    blocks.append(dict(type="pagebreak"))
    block("h2",title)
    block("p",comm.doc)
    embedded=[]
    for frag in inter.get("fragments",[]):
        if frag["_type"]=="UMLInteractionUse":
            rules = sequence_rules.get(frag["_id"], ())
            prefix = qualifier(rules)
            summary = "Вложенный этап — " + (prefix+" " if prefix else "") + frag["name"]+"."
            block("p",summary)
            embedded.append(summary)
    blocks.append(dict(type="image",path=f"../03_Изображения/PNG/{stem}.png",caption=f"Рисунок {i} – "+inter["name"]))
    rows=[["Связь и сообщения","Содержание обмена"]]
    for link in comm.links:
        rows.append([it.lls[link.a].type_name+" ↔ "+it.lls[link.b].type_name, ", ".join(str(m.no) for m in link.msgs)+". "+ " ".join(m.doc for m in link.msgs if m.kind!="reply")])
    for m in it.msgs:
        rows.append([str(m.no)+". "+it.lls[m.a].type_name+" → "+it.lls[m.b].type_name,(m.qualifier+" " if m.qualifier else "")+m.label().split(" : ",1)[-1]])
    tables.append(dict(type="table",caption=f"Таблица {i} – "+inter["name"],rows=rows))
    notes.extend(["## "+title,"",comm.doc,""]+embedded+[""]+[f"- {a} — {b}" for a,b in rows[1:]]+[""])
block("h1","4 Документирование связей и сообщений")
blocks.extend(tables)
block("h1","5 Вывод")
block("p","Диаграммы раскрывают обмен сообщениями для семи вариантов использования. При проверке объявления сервис получает оценку описания и сопоставляет цену с данными карточки. При осмотре сервис отдельно обращается к анализу упаковки и, при наличии снимка, к сравнению самой детали. Оба сценария завершаются формированием заключения и сохранением результата проверки.")
def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
dump(HERE/"ЛР6_Коммуникации.mdj",project)
tree.write(HERE/"ЛР6_Коммуникации.uml",encoding="utf-8",xml_declaration=True)
(docs/"Документирование_диаграмм.md").write_text("\n".join(notes),encoding="utf-8")
spec=report/"_содержание_отчёта.json"
dump(spec,dict(include_title=False,title=dict(student="",topic="ДИАГРАММА КОММУНИКАЦИИ"),blocks=blocks))
subprocess.run(["node",str(TOOLS/"docx_report.js"),str(spec),str(report/"Отчёт_ЛР6_Диаграмма_коммуникации.docx")],check=True)
