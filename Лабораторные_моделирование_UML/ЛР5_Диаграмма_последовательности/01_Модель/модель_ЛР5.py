"""Сборка диаграмм по операциям накопительной модели и экспорт отчёта."""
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
TOOLS = ROOT / "_инструменты"
sys.path.append(str(TOOLS))
import seq_render
import sequence
import staruml_mdj as mdj
from staruml_xpd import Obj

prior = next(ROOT.glob("ЛР4*/01*"))
project = json.loads(next(prior.glob("*.mdj")).read_text(encoding="utf-8-sig"))


def nodes(value):
    if isinstance(value, dict):
        if "_id" in value:
            yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


elements = {(n["_type"], n.get("name")): n for n in nodes(project)}
classes = {name: n for (kind, name), n in elements.items() if kind == "UMLClass"}
actors = {name: n for (kind, name), n in elements.items() if kind == "UMLActor"}
operations = {(name, op["name"]): op for name, c in classes.items() for op in c.get("operations", [])}
cm = SimpleNamespace(cls={}, rel_order=[])
for name, c in classes.items():
    ops = [SimpleNamespace(name=o["name"], params=[(p["name"], p.get("type")) for p in o.get("parameters", []) if p.get("name")]) for o in c.get("operations", [])]
    cm.cls[name] = SimpleNamespace(name=name, ops=ops, interface=False)
ucs = ["Регистрация и вход в систему", "Удалённая проверка объявления", "Проверка товара на месте",
       "Работа с историей проверок", "Ведение базы знаний", "Разметка датасета", "Администрирование системы"]
interactions = {}
for i, section in enumerate((HERE / "Взаимодействия.txt").read_text(encoding="utf-8-sig").strip().split("\n\n"), 1):
    head, doc, *lines = section.splitlines()
    uc, name, participants = head.split("|")
    it = sequence.Interaction(i, name, doc, f"SD{i:02d} – {name}", doc, owner=ucs[int(uc)-1], cls_model=cm)
    interactions[i] = it
    for index, participant in enumerate(participants.split(";")):
        kind = "UMLActor" if participant in actors else "UMLClass"
        n = elements[kind, participant]
        opts = dict(actor=participant, actor_name=participant) if participant in actors else dict(cls=participant, stereo=n.get("stereotype", ""))
        it.lifeline(str(index), doc=n.get("documentation") or participant, **opts)
    stack = []
    for line in lines:
        kind, *args = line.split("|")
        if kind in ("enter", "call"):
            pair, op, reply, description = args
            params = dict(ret=reply or None, doc=description, ret_doc=f"Получатель возвращает результат операции «{op}».")
            if kind == "enter":
                ctx = it.enter(*pair, op, **params)
                ctx.__enter__()
                stack.append(ctx)
            else:
                it.call(*pair, op, **params)
        elif kind == "close":
            stack.pop().__exit__(None, None, None)
        elif kind == "ref":
            it.ref(int(args[0]), list(args[1]), "Вложенное взаимодействие раскрыто на отдельной диаграмме.")
        elif kind == "end":
            it.end()
        elif kind == "else":
            it.else_(args[0], guard_doc=args[0].capitalize()+".")
        else:
            getattr(it, kind)(args[0], doc={"opt":"Необязательный этап.", "alt":"Выбор одной из ветвей.", "loop":"Повторение действий."}[kind], guard_doc=args[0].capitalize()+".")
    assert not stack

uri = "http://www.plasticsoftware.com/products/plastic"
ET.register_namespace("XPD", uri)
tag = "{"+uri+"}"
tree = ET.parse(next(prior.glob("*.uml")))
def attr(o, name):
    return o.findtext(tag+"ATTR[@name='"+name+"']")
def add_slot(el, property_name):
    count = el.find(tag+"ATTR[@name='#"+property_name+"']")
    if count is None:
        count = ET.SubElement(el, tag+"ATTR", name="#"+property_name, type="integer")
    i = int(count.text or 0)
    count.text = str(i+1)
    return f"{property_name}[{i}]"

xml_objects = {(e.get("type"), attr(e,"Name")): e for e in tree.iter(tag+"OBJ")}
xml_by_guid = {e.get("guid"): e for e in tree.iter(tag+"OBJ")}
def proxy(el):
    stub = Obj(el.get("type"))
    stub.guid = el.get("guid")
    return stub

c5 = {n: proxy(xml_objects["UMLClass", n]) for n in classes}
a5 = {n: proxy(xml_objects["UMLActor", n]) for n in actors}
op5 = {(name, attr(op,"Name")):proxy(op) for name in classes for op in xml_objects["UMLClass",name].findall(tag+"OBJ[@type='UMLOperation']")}
back = {}
legacy = []
for it in interactions.values():
    for r in it.refs:
        r.name = interactions[r.target].name
    it.layout()
    sequence.mdj_interaction(mdj,elements["UMLUseCase",it.owner],it,classes,operations,actors)
    owner = xml_objects["UMLUseCase",it.owner]
    legacy.append((owner, sequence.xpd_interaction(proxy(owner),it,c5,op5,a5,back)))
sequence.mdj_resolve_refs(interactions,mdj.ref)
sequence.xpd_resolve_refs(interactions)
for rec in back.values():
    original = xml_by_guid.get(rec["obj"].guid)
    if original is not None:
        for prop in ("Instances","CallActions","CreateActions"):
            for obj in rec.get(prop, []):
                ET.SubElement(original,tag+"REF", name=add_slot(original,prop)).text=obj.guid
for owner, col in legacy:
    parts=[]
    col.write(parts,add_slot(owner,"OwnedCollaborationInstanceSets"))
    owner.append(ET.fromstring('<root xmlns:XPD="'+uri+'">'+"".join(parts)+'</root>')[0])
tree.write(HERE/"ЛР5_Последовательности.uml",encoding="utf-8",xml_declaration=True)
def dump(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
dump(HERE/"ЛР5_Последовательности.mdj",project)
ids = {n["_id"]:n for n in nodes(project)}
diagrams = {n["name"]:n for n in ids.values() if n["_type"]=="UMLSequenceDiagram"}
pictures = LAB/"03_Изображения"
report = LAB/"04_Отчёт"
docs = LAB/"02_Документирование"
for folder in (pictures/"SVG",pictures/"PNG",report,docs):
    folder.mkdir(parents=True,exist_ok=True)
blocks = []
def block(kind, text):
    blocks.append(dict(type=kind,text=text))
block("h1","1 Тема")
block("p","Диаграмма последовательности. Тема ВКР — «Разработка программного обеспечения для оценки подлинности автозапчастей на основе методов нейросетевого анализа».")
block("h1","2 Задание")
block("p","Построить диаграммы последовательности для сценариев системы с опорой на варианты использования, диаграммы деятельности, автоматов и классов. Показать участников взаимодействий, порядок сообщений и условия выполнения. Документировать элементы модели.")
block("h1","3 Диаграммы последовательности")
block("p","Диаграммы читаются сверху вниз. Сплошная стрелка обозначает вызов операции, пунктирная — возврат результата. Узкая полоса на линии жизни показывает время выполнения операции. Рамка ref отсылает к именованному взаимодействию, alt разделяет альтернативы, opt задаёт необязательный этап, loop — повторение.")
tables = []
notes = ["# Документирование диаграмм последовательности",""]
for i,it in interactions.items():
    d = diagrams[it.diagram]
    svg = seq_render.render(d,ids)
    stem=f"SD{i:02d}"
    (pictures/"SVG"/(stem+".svg")).write_text(svg,encoding="utf-8")
    cairosvg.svg2png(bytestring=svg.encode(),write_to=str(pictures/"PNG"/(stem+".png")),scale=2)
    print(stem,seq_render.check(d,ids),flush=True)
    blocks.append(dict(type="pagebreak"))
    block("h2",it.diagram)
    block("p",it.doc)
    blocks.append(dict(type="image",path=f"../03_Изображения/PNG/{stem}.png",height_cm=14.7,caption=f"Рисунок {i} – {it.name}"))
    notes.extend(["## "+it.diagram,"",it.owner+". "+it.doc,""])
    rows=[["Участник или сообщение","Назначение"]]
    for ll in it.lls.values():
        rows.append([ll.type_name,ll.doc])
    for m in it.msgs:
        if m.kind!="reply":
            rows.append([f"{m.no}. {m.op}",m.doc])
    for r in it.refs:
        rows.append([f"ref → SD{r.target:02d}",r.name])
    tables.append(dict(type="table",caption=f"Таблица {i} – Участники и сообщения",rows=rows))
    notes.extend([f"- {a} — {b}" for a,b in rows[1:]]+[""])
block("h1","4 Документирование взаимодействий")
blocks.extend(tables)
block("h1","5 Вывод")
block("p","Для семи вариантов использования построены диаграммы взаимодействия. Удалённая проверка возвращает риск и чек-лист для получения товара. При осмотре оценка коробки дополняется проверкой самой детали, если её удалось сфотографировать. Вызовы сервисов связаны с операциями классов ЛР4, поэтому по каждому сообщению можно определить ответственный класс.")
(docs/"Документирование_диаграмм.md").write_text("\n".join(notes),encoding="utf-8")
spec = report/"_содержание_отчёта.json"
dump(spec,dict(include_title=False,title=dict(student="",topic="ДИАГРАММА ПОСЛЕДОВАТЕЛЬНОСТИ"),blocks=blocks))
subprocess.run(["node",str(TOOLS/"docx_report.js"),str(spec),str(report/"Отчёт_ЛР5_Диаграмма_последовательности.docx")],check=True)
