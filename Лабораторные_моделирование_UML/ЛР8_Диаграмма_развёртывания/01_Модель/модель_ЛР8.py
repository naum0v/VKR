"""Добавляет диаграмму размещения к модели ЛР7 и формирует отчёт."""
import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
import cairosvg

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parent
TOOLS = ROOT / "_инструменты"
sys.path.append(str(TOOLS))
from staruml_mdj import node, ref
from staruml_xpd import new_guid

prior = next(ROOT.glob("ЛР7*/01*"))
project = json.loads(next(prior.glob("*.mdj")).read_text(encoding="utf-8-sig"))
xml = ET.parse(next(prior.glob("*.uml")))
uri = "http://www.plasticsoftware.com/products/plastic"
ET.register_namespace("XPD", uri)
T = "{"+uri+"}"

def slot(parent, key):
    count = parent.find(T+"ATTR[@name='#"+key+"']")
    if count is None:
        count = ET.SubElement(parent,T+"ATTR",name="#"+key,type="integer")
    index = int(count.text or 0)
    count.text = str(index+1)
    return f"{key}[{index}]"

def obj(parent, key, typ):
    return ET.SubElement(parent,T+"OBJ",name=key,type=typ,guid=new_guid())

def attr(parent,key,value,typ="string"):
    ET.SubElement(parent,T+"ATTR",name=key,type=typ).text=str(value)

def link(parent,key,target):
    ET.SubElement(parent,T+"REF",name=key).text=target.get("guid")

def walk(item):
    if isinstance(item,list):
        for v in item: yield from walk(v)
    elif isinstance(item,dict):
        if "_id" in item: yield item
        for v in item.values(): yield from walk(v)

xitems={(e.get("type"), e.findtext(T+"ATTR[@name='Name']")):e for e in xml.iter(T+"OBJ")}
items={(e["_type"],e.get("name")):e for e in walk(project)}
title="Размещение локального прототипа"
DEMO_SCOPE = 'В демонстрации интерфейс и прикладные службы работают на одном компьютере. Для входа используются подготовленные учётные записи. Отправка почты и автоматический запрос цен у внешнего источника предусмотрены в полной системе. Для демонстрации диапазоны по артикулам заранее загружаются в catalog.sqlite из подготовленного снимка рыночных данных с датой актуальности. При отсутствии или истечении срока действия диапазона проверка продолжается без ценового признака.'
description="На компьютере пользователя среда Python выполняет четыре модуля. Веса, эталоны, база и перечень зависимостей размещены в локальной файловой системе. Вложение обозначает размещение, пунктирные стрелки — использование данных."
parent=items["UMLModel","Deployment View"]
xp=xitems["UMLModel","Deployment View"]
diagram=node("UMLDeploymentDiagram",parent,name=title,documentation=description+" "+DEMO_SCOPE,ownedViews=[])
parent.setdefault("ownedElements",[]).append(diagram)
xd=obj(xp,slot(xp,"OwnedDiagrams"),"UMLDeploymentDiagram")
attr(xd,"Name",title)
attr(xd,"Documentation",description+" "+DEMO_SCOPE)
link(xd,"DiagramOwner",xp)
dv=obj(xd,"DiagramView","UMLDeploymentDiagramView")
link(dv,"Diagram",xd)
views={}
models={}
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="555" viewBox="0 0 720 555"><rect width="100%" height="100%" fill="white"/>']
def label(x,y,text,size=17):
    svg.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-family="DejaVu Sans" font-size="{size}">{escape(text)}</text>')

def shape(name,kind,st,doc,box,container=None):
    x,y,w,h=box
    if kind=="Node":
        owner,xowner=models[container] if container else (parent,xp)
        m=node("UMLNode",owner,name=name,stereotype=st,documentation=doc)
        owner.setdefault("ownedElements",[]).append(m)
        xm=obj(xowner,slot(xowner,"OwnedElements"),"UMLNode")
        attr(xm,"Name",name)
        attr(xm,"Documentation",doc)
        attr(xm,"StereotypeName",st)
        link(xm,"Namespace",xowner)
    else:
        m=items["UMLComponent",name]
        xm=xitems["UMLComponent",name]
        st=m["stereotype"]
    models[name]=(m,xm)
    v=node("UML"+kind+"View",diagram,model=ref(m),left=x,top=y,width=w,height=h,stereotypeDisplay="label",suppressAttributes=True,suppressOperations=True)
    diagram["ownedViews"].append(v)
    xv=obj(dv,slot(dv,"OwnedViews"),"UML"+kind+"View")
    for key,value in zip(("Left","Top","Width","Height"),box):
        attr(xv,key,value,"integer")
    link(xv,"Model",xm)
    link(xm,slot(xm,"Views"),xv)
    if container:
        pv,px=views[container]
        v["containerView"]=ref(pv)
        pv.setdefault("containedViews",[]).append(ref(v))
        link(xv,"ContainerView",px)
        link(px,slot(px,"ContainedViews"),xv)
    nc=obj(xv,"NameCompartment","UMLNameCompartmentView")
    for fld,text in (("NameLabel",name),("StereotypeLabel","«"+st+"»")):
        attr(obj(nc,fld,"LabelView"),"Text",text)
    views[name]=(v,xv)
    if kind=="Node":
        svg.append(f'<path d="M{x} {y} l10 -9 h{w} v{h} l-10 9 M{x+w} {y} l10 -9" fill="none" stroke="black"/>')
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="white" stroke="black"/>')
    label(x+w/2,y+19,"«"+st+"»",14)
    label(x+w/2,y+41,name)

host="Компьютер пользователя"
env="Среда Python"
shape(host,"Node","device","Единственное физическое устройство прототипа. На нём выполняется проверка и сохраняются её результаты.",(16,22,674,510))
shape(env,"Node","execution environment","Интерпретатор Python с установленными зависимостями загружает модули приложения. Встроенная библиотека SQLite открывает локальную базу.",(45,98,275,390),host)
files=[
 ("ui.py",env,166,"Точка входа. Принимает данные объявления или осмотра и показывает результат."),
 ("application.py",env,240,"Координирует анализ, объединяет признаки и формирует итоговую рекомендацию."),
 ("inference.py",env,314,"Выполняет модели анализа текста, упаковки и самой детали с выбранной версией весов."),
 ("storage.py",env,408,"Читает каталог и эталонные снимки, записывает результат проверки и версию модели."),
 ("requirements.txt",host,166,"Список зависимостей для установки среды Python перед первым запуском."),
 ("models/",host,314,"Каталог с версиями весов моделей, которые inference.py загружает для анализа."),
 ("references/",host,381,"Каталог эталонных изображений коробок и деталей. Записи каталога связывают эталоны с артикулами."),
 ("catalog.sqlite",host,451,"Файл базы SQLite с каталогом и историей проверок. Модуль хранения читает и обновляет его локально.")]
for name,container,y,doc in files:
    shape(name,"Component","",doc,(69 if container==env else 457,y,218,52),container)
for a,b,pts in [
 ("inference.py","models/",[(287,340),(457,340)]),
 ("storage.py","references/",[(287,428),(389,428),(389,407),(457,407)]),
 ("storage.py","catalog.sqlite",[(287,445),(368,445),(368,477),(457,477)])]:
    ma,xa=models[a]
    mb,xb=models[b]
    dep=next(n for n in ma["ownedElements"] if n.get("_type")=="UMLDependency" and n["target"]==ref(mb))
    xdep=next(n for n in xa.findall(T+"OBJ[@type='UMLDependency']") if n.findtext(T+"REF[@name='Supplier']")==xb.get("guid"))
    va,xva=views[a]
    vb,xvb=views[b]
    view=node("UMLDependencyView",diagram,model=ref(dep),tail=ref(va),head=ref(vb),lineStyle=0,points=";".join(f"{x}:{y}" for x,y in pts))
    diagram["ownedViews"].append(view)
    xv=obj(dv,slot(dv,"OwnedViews"),"UMLDependencyView")
    attr(xv,"Points",";".join(f"{x},{y}" for x,y in pts),"Points")
    for key,target in (("Model",xdep),("Tail",xva),("Head",xvb)):
        link(xv,key,target)
    link(xdep,slot(xdep,"Views"),xv)
    points=" ".join(f"{x},{y}" for x,y in pts)
    x,y=pts[-1]
    svg.append(f'<polyline points="{points}" stroke="black" fill="none" stroke-dasharray="6 4"/><path d="M{x-9} {y-5} L{x} {y} l-9 5" fill="none" stroke="black"/>')
svg.append("</svg>")
pics=LAB/"03_Изображения"
docs=LAB/"02_Документирование"
report=LAB/"04_Отчёт"
for p in (pics/"PNG",pics/"SVG",docs,report):
    p.mkdir(parents=True,exist_ok=True)
data="\n".join(svg)
(pics/"SVG/D01.svg").write_text(data,encoding="utf-8")
cairosvg.svg2png(bytestring=data.encode(),write_to=str(pics/"PNG/D01.png"),scale=2)
def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
dump(HERE/"ЛР8_Развёртывание.mdj",project)
xml.write(HERE/"ЛР8_Развёртывание.uml",encoding="utf-8",xml_declaration=True)
blocks=[]
def block(kind,text):blocks.append(dict(type=kind,text=text))
block("h1","1 Тема")
block("p","Диаграмма размещения (развёртывания). Тема ВКР — «Разработка программного обеспечения для оценки подлинности автозапчастей на основе методов нейросетевого анализа».")
block("h1","2 Задание")
block("p","Построить диаграмму развёртывания прототипа по составу поставки из ЛР7. Указать устройства и среды исполнения, разместить программные модули и данные, описать способ доступа к ним.")
block("h1","3 Размещение прототипа")
block("p",DEMO_SCOPE)
block("p","Для локального варианта из ЛР7 достаточно одного компьютера. При установке по requirements.txt подготавливается среда Python. При запуске ui.py открывает интерфейс, а application.py передаёт текст или снимки в inference.py. Веса загружаются из каталога models/.")
block("p","При проверке на месте storage.py находит карточку артикула в catalog.sqlite и получает эталонное изображение из references/. После анализа приложение сохраняет заключение и версию модели в базе. SQLite работает в процессе приложения, обмен с базой идёт через локальный файл.")
blocks.append(dict(type="pagebreak"))
block("h2","3.1 Диаграмма развёртывания")
block("p",description)
blocks.append(dict(type="image",path="../03_Изображения/PNG/D01.png",caption="Рисунок 1 – Размещение артефактов прототипа на компьютере пользователя"))
block("p","Четыре модуля внутри среды Python показаны по месту исполнения. Остальные четыре элемента внутри устройства показаны по месту хранения. Файл requirements.txt используется при установке. Три стрелки отражают обращения к данным во время проверки.")
blocks.append(dict(type="pagebreak"))
block("h1","4 Документирование диаграммы")
rows=[["Элемент","Назначение и размещение"],[host,models[host][0]["documentation"]],[env,models[env][0]["documentation"]]]+[[n,d] for n,c,y,d in files]
blocks.append(dict(type="table",caption="Таблица 1 – Узлы и размещённые артефакты",rows=rows))
block("h1","5 Вывод")
block("p","Все восемь артефактов поставки ЛР7 размещены на одном устройстве. Такое развёртывание позволяет выполнить анализ по установленным весам и эталонам и сохранить результат в локальной базе.")
(docs/"Документирование_диаграммы.md").write_text("# "+title+"\n\n"+description+"\n\n"+DEMO_SCOPE+"\n\n"+"\n".join("- "+n+" — "+d for n,d in rows[1:]),encoding="utf-8")
spec=report/"_содержание_отчёта.json"
dump(spec,dict(include_title=False,title=dict(student="",topic="ДИАГРАММА РАЗВЁРТЫВАНИЯ"),blocks=blocks))
subprocess.run(["node",str(TOOLS/"docx_report.js"),str(spec),str(report/"Отчёт_ЛР8_Диаграмма_развёртывания.docx")],check=True)
