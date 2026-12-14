"""Компонентное представление проектируемого Python-прототипа, ЛР7."""
import json
import math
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

prior = next(ROOT.glob("ЛР6*/01*"))
project = json.loads(next(prior.glob("*.mdj")).read_text(encoding="utf-8-sig"))
uri = "http://www.plasticsoftware.com/products/plastic"
ET.register_namespace("XPD", uri)
T = "{"+uri+"}"
xml = ET.parse(next(prior.glob("*.uml")))


def walk(item):
    if isinstance(item, list):
        for child in item:
            yield from walk(child)
    elif isinstance(item, dict):
        if "_id" in item:
            yield item
        for child in item.values():
            yield from walk(child)


def attr(el, key, value, typ="string"):
    ET.SubElement(el,T+"ATTR",name=key,type=typ).text=str(value)


def slot(el, key):
    counter=el.find(T+"ATTR[@name='#"+key+"']")
    if counter is None:
        counter=ET.SubElement(el,T+"ATTR",name="#"+key,type="integer")
    i=int(counter.text or 0)
    counter.text=str(i+1)
    return f"{key}[{i}]"


def obj(el,key,typ):
    return ET.SubElement(el,T+"OBJ",name=key,type=typ,guid=new_guid())


def link(el,key,target):
    ET.SubElement(el,T+"REF",name=key).text=target.get("guid")


def xname(el):
    return el.findtext(T+"ATTR[@name='Name']")


models={n["name"]:n for n in walk(project) if n["_type"]=="UMLClass"}
xclasses={xname(n):n for n in xml.iter(T+"OBJ") if n.get("type")=="UMLClass"}
parent=next(n for n in project["ownedElements"] if n["name"]=="Component View")
xp=next(n for n in xml.iter(T+"OBJ") if xname(n)=="Component View" and n.get("type") in ("UMLModel","UMLPackage"))
pkg=node("UMLPackage",parent,name="Компоненты оценки подлинности",ownedElements=[])
parent.setdefault("ownedElements",[]).append(pkg)
xpack=obj(xp,slot(xp,"OwnedElements"),"UMLPackage")
attr(xpack,"Name",pkg["name"])
link(xpack,"Namespace",xp)
elements={}
relations={}

def define(key, name, kind, stereo, doc):
    if kind=="Class":
        elements[key]=(models[name],xclasses[name],kind,stereo)
        return
    m=node("UML"+kind,pkg,name=name,documentation=doc)
    if stereo:
        m["stereotype"]=stereo
    pkg["ownedElements"].append(m)
    x=obj(xpack,slot(xpack,"OwnedElements"),"UML"+kind)
    attr(x,"Name",name)
    attr(x,"Documentation",doc)
    if stereo:
        attr(x,"StereotypeProfile","UMLStandard")
        attr(x,"StereotypeName",stereo)
    link(x,"Namespace",xpack)
    elements[key]=(m,x,kind,stereo)


modules=[
 ("ui","Интерфейс пользователя","ui.py","Принимает данные объявления и снимки осмотра, показывает заключение, историю и рабочие формы сотрудников.","Форма входа|Форма объявления|Форма осмотра|Экран истории|Панель базы знаний|Форма разметки|Панель администратора"),
 ("app","Прикладные службы","application.py","Координируют проверку, объединяют признаки, формируют рекомендацию и сохраняют результат. Управляют доступом, разметкой и версиями.","Служба доступа|Анализ объявления|Анализ осмотра|История проверок|Редактор каталога|Служба разметки|Управление системой|Синтез оценки"),
 ("ml","Нейросетевой анализ","inference.py","Оценивает текст объявления, полиграфию упаковки и признаки самой детали. Возвращает оценки и найденные расхождения.","Оценка текста|Анализ упаковки|Сравнение детали"),
 ("db","Данные и каталог","storage.py","Представляет предметные данные и сохраняет проверки, версии, эталоны и записи аудита.","Учётная запись|Объявление|Осмотр|Проверка|Карточка детали|Пример|Версия модели|Заключение|Визуальный эталон|Версия выборки|Элемент выборки|Запуск модели|Запись аудита")]
for k,n,f,doc,classes in modules:
    define(k,n,"Component","",doc)
    define(k+"f",f,"Component","source","Исходный и интерпретируемый модуль. "+doc)
    for c in classes.split("|"):
        define(c,c,"Class",models[c].get("stereotype",""),"")
contracts=[
 ("api","Операции приложения","Формы вызывают операции проверки, истории и управления с учётом роли пользователя."),
 ("predict","Оценка признаков","Прикладные службы передают текст или снимок и получают оценку признака для заключения."),
 ("data","Доступ к данным","Службы запрашивают карточки и эталоны, записывают результат, версию модели и события аудита.")]
for k,n,doc in contracts:
    define(k,n,"Interface","",doc)
define("weights","models/","Component","data","Версионированные веса моделей текста, упаковки и детали. Версия фиксируется при проверке.")
define("catalog","catalog.sqlite","Component","database","Начальная база прототипа с каталогом и рыночными диапазонами. При эксплуатации пополняется проверками и историей.")
define("refs","references/","Component","data","Эталонные изображения упаковок и деталей, связанные с карточками артикулов.")
define("req","requirements.txt","Component","document","Перечень зависимостей Python, необходимый для воспроизводимой установки среды.")
plots=[]
# Позиции задаются центрами. Точки ломаной выводятся из портов соседних фигур.
def plot(title,desc,positions,edges):
    plots.append((title,desc,positions,edges))
def edge(a,b,kind,doc):
    return a,b,kind,doc
def overview(file=False):
    suffix="f" if file else ""
    u,a,m,d=[k+suffix for k in ("ui","app","ml","db")]
    pos={u:(325,55),"api":(325,145),a:(325,235),"predict":(165,345),"data":(485,345),m:(165,455),d:(485,455)}
    edges=[edge(u,"api","use","Передаёт запрос пользователя и получает результат."),edge(a,"api","real","Предоставляет операции прикладных сценариев."),edge(a,"predict","use","Запрашивает оценку доступных признаков."),edge(m,"predict","real","Реализует оценку текста и изображений."),edge(a,"data","use","Читает каталог и сохраняет проверку."),edge(d,"data","real","Предоставляет операции чтения и записи.")]
    return pos,edges
plot("Компоненты и интерфейсы","Форма передаёт запрос прикладной службе. Та запрашивает оценки признаков и сведения каталога через два независимых интерфейса. При осмотре без фото детали вывод учитывает ограниченную полноту проверки.",*overview())
pos={}
edges=[]
pairs=[("Форма объявления","Форма осмотра"),("Анализ объявления","Анализ осмотра"),("Оценка текста","Сравнение детали"),("Карточка детали","Проверка")]
for j,((k,n,f,doc,classes),pair) in enumerate(zip(modules,pairs)):
    y=65+j*142
    pos[k+"f"]=(145,y+25)
    for dy,c in zip((0,72),pair):
        pos[c]=(525,y+dy)
        edges.append(edge(k+"f",c,"manifest",f"Файл {f} содержит реализацию класса «{c}»."))
plot("Модель исходного кода","Для двух основных сценариев показано размещение ключевых классов ЛР4 в исходных модулях. Полное распределение классов приведено в таблице 2.",pos,edges)
plot("Модель исполняемого кода","Для прототипа выбран интерпретируемый Python. Точка входа ui.py запускает интерфейс и передаёт операции модулю application.py. Модуль приложения подключает inference.py и storage.py. На рисунке показаны четыре исполняемых интерпретатором файла.",{k+"f":(180+295*(i%2),75+105*(i//2)) for i,(k,*_) in enumerate(modules)},[])
pos,edges=overview(True)
pos.update(weights=(130,575),catalog=(374,575),refs=(598,575))
edges.extend([edge("mlf","weights","use","При инициализации загружает веса выбранной версии."),edge("dbf","catalog","use","Читает и обновляет записи базы прототипа."),edge("dbf","refs","use","Получает эталонные снимки по ссылкам карточки.")])
pos["req"]=(115,55)
plot("Модель поставляемых артефактов","Комплект включает четыре модуля программы, версии весов, начальную базу, эталоны и перечень зависимостей. Интерфейсы показывают обмен вызовами и данными между модулями. Перечень зависимостей используется при установке.",pos,edges)

def relation(a,b,k,doc):
    key=(a,b,k)
    if key in relations:return relations[key]
    ma,xa,*_=elements[a]
    mb,xb,*_=elements[b]
    typ="UMLInterfaceRealization" if k=="real" else "UMLDependency"
    xt="UMLRealization" if k=="real" else "UMLDependency"
    m=node(typ,ma,source=ref(ma),target=ref(mb),documentation=doc)
    ma.setdefault("ownedElements",[]).append(m)
    x=obj(xa,slot(xa,"OwnedElements"),xt)
    link(x,"Namespace",xa)
    link(x,"Client",xa)
    link(x,"Supplier",xb)
    link(xa,slot(xa,"ClientDependencies"),x)
    link(xb,slot(xb,"SupplierDependencies"),x)
    attr(x,"Documentation",doc)
    if k=="manifest":
        m["stereotype"]=k
        attr(x,"StereotypeProfile","UMLStandard")
        attr(x,"StereotypeName",k)
    relations[key]=(m,x)
    return m,x

def point(center,other):
    x,y=center
    dx,dy=other[0]-x,other[1]-y
    t=min(96/abs(dx) if dx else math.inf,25/abs(dy) if dy else math.inf)
    return round(x+t*dx),round(y+t*dy)

def txt(x,y,s,size=16):
    return f'<text x="{x}" y="{y}" text-anchor="middle" font-family="DejaVu Sans" font-size="{size}">{escape(s)}</text>'

fig=LAB/"03_Изображения"
report=LAB/"04_Отчёт"
docs=LAB/"02_Документирование"
for path in (fig/"PNG",fig/"SVG",docs,report):path.mkdir(parents=True,exist_ok=True)
notes=[]
tables=[]
blocks=[]
def block(kind,text):blocks.append(dict(type=kind,text=text))
block("h1","1 Тема")
block("p","Диаграмма компонентов. Тема ВКР — «Разработка программного обеспечения для оценки подлинности автозапчастей на основе методов нейросетевого анализа».")
block("h1","2 Задание")
block("p","Разработать компонентное представление системы. Определить предоставляемые и потребляемые интерфейсы, связать классы с файлами исходного кода, показать исполняемые и поставляемые артефакты. Документировать элементы и отношения модели.")
block("h1","3 Проектные решения")
block("p",'В демонстрации интерфейс и прикладные службы работают на одном компьютере. Для входа используются подготовленные учётные записи. Отправка почты и автоматический запрос цен у внешнего источника предусмотрены в полной системе. Для демонстрации диапазоны по артикулам заранее загружаются в catalog.sqlite из подготовленного снимка рыночных данных с датой актуальности. При отсутствии или истечении срока действия диапазона проверка продолжается без ценового признака.')
block("p","В качестве варианта реализации принят модульный Python-прототип с локальной базой SQLite. Разделение на четыре модуля позволяет обновлять веса анализа независимо от форм ввода и алгоритма формирования заключения. Имена файлов и формат поставки задаются на этапе проектирования.")
block("p","При удалённой проверке сервис анализирует описание и доступные изображения объявления, учитывает цену и выдаёт чек-лист. При получении товара отдельно проверяются упаковка и содержимое. Код Tested.Genuine покупатель проверяет вручную на официальном сайте.")
for i,(title,desc,pos,edges) in enumerate(plots,1):
    dg=node("UMLComponentDiagram",pkg,name=title,documentation=desc,ownedViews=[])
    pkg["ownedElements"].append(dg)
    xd=obj(xpack,slot(xpack,"OwnedDiagrams"),"UMLComponentDiagram")
    attr(xd,"Name",title);attr(xd,"Documentation",desc);link(xd,"DiagramOwner",xpack)
    dv=obj(xd,"DiagramView","UMLComponentDiagramView");link(dv,"Diagram",xd)
    height=max(y for x,y in pos.values())+60
    width=max(x for x,y in pos.values())+112
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><rect width="100%" height="100%" fill="white"/>']
    views={}
    rows=[["Элемент","Назначение"]]
    for k,(x,y) in pos.items():
        m,xm,kind,st=elements[k]
        n=m["name"]
        label=st or {"Component":"component","Interface":"interface","Class":"class"}[kind]
        v=node("UML"+kind+"View",dg,model=ref(m),left=x-96,top=y-25,width=192,height=50,stereotypeDisplay="label",suppressAttributes=True,suppressOperations=True)
        dg["ownedViews"].append(v)
        xv=obj(dv,slot(dv,"OwnedViews"),"UML"+kind+"View")
        for key,val in (("Left",x-96),("Top",y-25),("Width",192),("Height",50)):attr(xv,key,val,"integer")
        link(xv,"Model",xm);link(xm,slot(xm,"Views"),xv)
        nc=obj(xv,"NameCompartment","UMLNameCompartmentView")
        for key,lab in (("NameLabel",n),("StereotypeLabel","«"+label+"»")):
            attr(obj(nc,key,"LabelView"),"Text",lab)
        views[k]=(v,xv)
        svg.extend([f'<rect x="{x-96}" y="{y-25}" width="192" height="50" stroke="black" fill="white"/>',txt(x,y-5,"«"+label+"»",13),txt(x,y+16,n)])
        rows.append([n,m.get("documentation","")])
    for a,b,k,doc in edges:
        m,xm=relation(a,b,k,doc)
        start=point(pos[a],pos[b]);end=point(pos[b],pos[a])
        va,xa=views[a];vb,xb=views[b]
        typ="UMLInterfaceRealizationView" if k=="real" else "UMLDependencyView"
        v=node(typ,dg,model=ref(m),tail=ref(va),head=ref(vb),points=";".join(f"{x}:{y}" for x,y in (start,end)),lineStyle=1)
        dg["ownedViews"].append(v)
        xv=obj(dv,slot(dv,"OwnedViews"),"UMLRealizationView" if k=="real" else typ)
        attr(xv,"Points",";".join(f"{x},{y}" for x,y in (start,end)),"Points")
        link(xv,"Model",xm);link(xv,"Tail",xa);link(xv,"Head",xb);link(xm,slot(xm,"Views"),xv)
        sx,sy=start;ex,ey=end
        ang=math.atan2(ey-sy,ex-sx)
        wings=[(ex-12*math.cos(ang+t),ey-12*math.sin(ang+t)) for t in (-0.48,0.48)]
        svg.append(f'<path d="M{sx} {sy} L{ex} {ey}" stroke="black" stroke-dasharray="6 4" fill="none"/>')
        svg.append(f'<path d="M{wings[0][0]} {wings[0][1]} L{ex} {ey} L{wings[1][0]} {wings[1][1]} '+('Z' if k=="real" else '')+'" stroke="black" fill="white"/>')
        if k=="manifest":svg.append(txt((sx+ex)/2,(sy+ey)/2-6,"«manifest»",13))
        rows.append([elements[a][0]["name"]+" → "+elements[b][0]["name"],doc])
    svg.append("</svg>")
    stem=f"C{i:02d}"
    data="\n".join(svg)
    (fig/"SVG"/(stem+".svg")).write_text(data,encoding="utf-8")
    cairosvg.svg2png(bytestring=data.encode(),write_to=str(fig/"PNG"/(stem+".png")),scale=2)
    blocks.append(dict(type="pagebreak"))
    block("h2",f"3.{i} "+title)
    block("p",desc)
    blocks.append(dict(type="image",path=f"../03_Изображения/PNG/{stem}.png",caption=f"Рисунок {i} – "+title,height_cm=16))
    if i==2:
        rows=[["Файл исходного кода","Классы модели ЛР4"]]+[[f,cs.replace("|",", ")] for k,n,f,d,cs in modules]
    if i==1:block("p","Пунктирная стрелка от потребителя указывает на требуемый интерфейс. Стрелка с замкнутым треугольником направлена от поставщика к реализуемому интерфейсу.")
    tables.append(dict(type="table",caption=f"Таблица {i} – "+title,rows=rows))
    notes.extend(["## "+title,"",desc,""]+["- "+a+" — "+b for a,b in rows[1:]]+[""])
blocks.append(dict(type="pagebreak"))
block("h1","4 Документирование компонентов и артефактов")
blocks.extend(tables)
block("h1","5 Вывод")
block("p","Компонентная модель связывает классы ЛР4 с четырьмя проектируемыми модулями. Интерфейс оценки признаков отделяет получение нейросетевых оценок от принятия решения по товару. В комплект поставки входят код, веса и эталоны, необходимые для проверки, и база для хранения каталога и истории.")
# Каждому классу ЛР4 соответствует исходный файл, включая классы вне обзорного рисунка.
for k,n,f,doc,classes in modules:
    for c in classes.split("|"):
        relation(k+"f",c,"manifest",f"Файл {f} содержит реализацию класса «{c}».")
spec=report/"_содержание_отчёта.json"
def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
dump(spec,dict(include_title=False,title=dict(student="",topic="ДИАГРАММА КОМПОНЕНТОВ"),blocks=blocks))
dump(HERE/"ЛР7_Компоненты.mdj",project)
xml.write(HERE/"ЛР7_Компоненты.uml",encoding="utf-8",xml_declaration=True)
(docs/"Документирование_диаграмм.md").write_text("\n".join(notes),encoding="utf-8")
subprocess.run(["node",str(TOOLS/"docx_report.js"),str(spec),str(report/"Отчёт_ЛР7_Диаграмма_компонентов.docx")],check=True)
