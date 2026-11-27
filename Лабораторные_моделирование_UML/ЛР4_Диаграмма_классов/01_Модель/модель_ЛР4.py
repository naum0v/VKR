"""Сборка накопительной модели ЛР4 и отчёта. Требуются CairoSVG и Node.js."""
import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import cairosvg

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parent
TOOLS = ROOT / "_инструменты"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(HERE))
import classdiagram as cd
import class_render
import mdj_render
import staruml_mdj

def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

m = cd.ClassModel()
for key, title, purpose in [
    ("ui", "Интерфейс", "Диалог с покупателем, экспертом и администратором."),
    ("logic", "Управление", "Координация сценариев и обработка данных."),
    ("data", "Предметные данные", "Состояние учётных записей, проверок, каталога и моделей.")]:
    m.package(key, title, purpose)

PRICE_OUTCOMES = ("ниже диапазона", "в диапазоне", "выше диапазона", "данных недостаточно")
PRICE_DOC = 'Сравнивает цену с актуальными границами. Значения на границах входят в диапазон. При отсутствии либо истечении срока действия диапазона возвращает «данных недостаточно». В этом случае ценовой признак не формируется.'

types = {"Оценка цены": "Допустимые значения — " + ", ".join(PRICE_OUTCOMES) + ".",
         "String":"Строка сохраняет буквенные обозначения и исходное написание.",
         "Integer":"Целое число используется для счётчика.", "Decimal":"Десятичное значение сохраняет точность денежной суммы.",
         "DateTime":"Дата и время определяют момент события.", "UUID":"Уникальный идентификатор сохраняет связь между записями.",
         "Image":"Изображение содержит визуальные признаки.", "Real":"Вещественное число представляет оценку качества.",
         "URI":"Адрес однозначно указывает на источник.", "Boolean":"Логическое значение фиксирует исход проверки условия.",
         "Void":"Операция изменяет состояние объекта."}

def operations(spec, doc):
    operation = cd.Op(spec, doc)
    args = [f"{n} ({t})" for n, t in operation.params]
    if args:
        operation.doc += " Входные данные — " + ", ".join(args) + "."
    operation.doc += " Результат — " + operation.ret + ". " + types.get(operation.ret, "Возвращается объект предметной области.")
    return [operation]

def attrs(spec):
    result = []
    for line in spec.split("|"):
        a = cd.Attr(line)
        a.doc = ("Граница срока действия рыночного диапазона для пропуска устаревших данных."
                 if a.name == "диапазон действителен до" else "") or f"Поле «{a.name}» хранится внутри объекта. " + types.get(a.type.split("[")[0], "Тип соответствует объекту предметной области.")
        result.append(a)
    return result

rows = json.loads((HERE / "сценарии.json").read_text(encoding="utf-8"))
groups = []
for i, (title, ui, udoc, uop, service, sdoc, sop, entity, edoc, fields, eop, refs) in enumerate(rows, 1):
    for pkg, name, stereo, doc, op, at in [
        ("ui",ui,"boundary",udoc,uop,[]), ("logic",service,"control",sdoc,sop,[]),
        ("data",entity,"entity",edoc,eop,attrs(fields))]:
        m.add(pkg,name,name,stereo,doc,attrs=at,ops=operations(op,PRICE_DOC if name == "Карточка детали" else doc))
    call = m.dep(ui,service,"call",f"Объект класса «{ui}» передаёт введённые данные и вызывает операцию «{sop.split('(')[0][1:]}» класса «{service}».")
    use = m.dep(service,entity,"use",sdoc+f" При выполнении операции используются данные объекта класса «{entity}».")
    groups.append((f"UC{i}. {title}",[ui,service,entity],[call,use],f"Прецедент UC{i}. Диаграммы ЛР2 и ЛР3 — {refs}. "+sdoc))

m.add("data","Заключение","Заключение","entity","Итог одной проверки с объяснением признаков и рекомендациями.",
      attrs=attrs("-уровень риска: String|-признаки: String[0..*]|-чек-лист: String[0..*]"))
for name, doc, op in [
    ("Оценка текста","Извлекает артикул, бренд и гарантию, ищет фразы-маркеры и оценивает описание моделью ruBERT.","+риск(описание: String): Real"),
    ("Сравнение детали","Сравнивает маркировку и материал детали с эталоном, выявляя подмену содержимого коробки.","+расхождение(снимок: Image): Real"),
    ("Синтез оценки","Объединяет доступные признаки текста, цены, упаковки и детали в оценку риска и чек-лист.","+сформировать(признаки: String[*]): Заключение")]:
    m.add("logic",name,name,"control",doc,ops=operations(op,doc))
for a,b,c,ref in [("Анализ объявления","Оценка текста","Синтез оценки","A03–A05"),
                  ("Анализ осмотра","Сравнение детали","Синтез оценки","A06–A08")]:
    groups.append((a+" и формирование результата",[b,a,c],
        [m.dep(a,b,"call",m.cls[b].doc),m.dep(a,c,"call",m.cls[c].doc)],ref+". "+m.cls[a].doc))
ownership = m.assoc("Учётная запись","Проверка","Каждая проверка принадлежит одному владельцу. В истории новой записи проверок может ещё не быть.",mult_a="1",mult_b="0..*")
for cls, spec, doc in [
    ("Служба доступа","+зарегистрировать(почта: String): Boolean","Создаёт неподтверждённую запись и передаёт ссылку почтовому сервису."),
    ("Служба доступа","+сбросить пароль(почта: String): Void","Отправляет одноразовую ссылку для восстановления доступа."),
    ("История проверок","+удалить(владелец: UUID, номер: UUID): Boolean","Удаляет проверку и снимки после проверки владельца и подтверждения в форме."),
    ("Редактор каталога","+обновить цены(артикул: String): Boolean","Обновляет рыночный диапазон при наличии предложений внешнего каталога."),
    ("Служба разметки","+собрать выборку(версия: String): Integer","Закрепляет версию выборки и возвращает число примеров. Материалы одного товара сохраняются в одной части выборки."),
    ("Управление системой","+назначить роль(запись: Учётная запись, роль: String): Boolean","Применяет изменение прав и записывает действие администратора в журнал."),
    ("Управление системой","+откатить(версия: Версия модели): Boolean","Возвращает архивную версию в работу с фиксацией смены статуса.")]:
    m.cls[cls].ops.extend(operations(spec,doc))
m.add("logic","Анализ упаковки","Анализ упаковки","control","Проверяет пригодность снимка, полиграфию и признаки переклейки. Проверку закрытого кода выполняет покупатель через сайт производителя.",
      ops=operations("+сравнить(осмотр: Осмотр, эталон: Карточка детали): Real","Возвращает оценку визуального расхождения с эталоном упаковки."))
groups.append(("Упаковка и визуальный эталон",["Анализ осмотра","Анализ упаковки","Карточка детали"],
    [m.dep("Анализ осмотра","Анализ упаковки","call","Организует анализ упаковки до осмотра самой детали."),
     m.dep("Анализ упаковки","Карточка детали","use","Выбирает по артикулу фотографии упаковки. При отсутствии эталона учитывает общие признаки бренда.")],
    "A06–A07, S07. Оригинальная упаковка допускает подмену содержимого, поэтому результат сравнения упаковки является одним из признаков итоговой оценки."))
groups.append(("Данные для удалённой оценки",["Карточка детали","Анализ объявления","Проверка"],
    [m.dep("Анализ объявления","Карточка детали","use","Сопоставляет заявленный артикул и цену с диапазоном в карточке детали."),
     m.dep("Анализ объявления","Проверка","instantiate","Создаёт запись для сохранения признаков объявления и показа результата в истории.")],
    "A03, A05, A09. Покупатель получает объяснение оценки и чек-лист проверки при получении."))
for title, doc, fields in [
    ("Визуальный эталон", "Фото оригинальной упаковки или детали и отметки характерных признаков.",
     "-вид: String|-фото: Image|-отметки: String[0..*]"),
    ("Версия выборки", "Зафиксированная версия разбиения размеченных примеров.",
     "-номер: String|-создана: DateTime"),
    ("Элемент выборки", "Участие примера в версии выборки с зафиксированной меткой и назначенной частью.",
     "-часть: String|-метка: String"),
    ("Запуск модели", "Запись о выполнении одного нейросетевого этапа анализа для конкретной проверки.",
     "-этап: String|-начат: DateTime|-статус: String"),
    ("Запись аудита", "Фиксирует, какое действие сотрудник выполнил над объектом и какие значения изменились.",
     "-время: DateTime|-действие: String|-объект: String|-было: String[0..1]|-стало: String[0..1]"),
]:
    m.add("data", title, title, "entity", doc, attrs=attrs(fields))

detail_groups = [
    ("Сущности каталога и аудита", ("Визуальный эталон", "Запись аудита"),
     "UC5 и UC7. Визуальный эталон хранит материал для сравнения, а журнал фиксирует ручные изменения."),
    ("Сущности выборки и анализа", ("Версия выборки", "Элемент выборки", "Запуск модели", "Заключение"),
     "UC6, UC7 и S06. Версия фиксирует разбиение выборки, а запись о запуске сохраняет сведения об этапе анализа."),
]

verdict = m.assoc(
    "Проверка", "Заключение",
    "Черновик и неуспешная проверка могут остаться без заключения. Готовое заключение принадлежит одной проверке и удаляется вместе с ней.",
    mult_a="1", mult_b="0..1", agg_a="composite",
)
listing = m.assoc(
    "Проверка", "Объявление", "Удалённая проверка хранит собственный снимок данных объявления и его приложения. При удалении проверки эти данные удаляются.",
    mult_a="1", mult_b="0..1", agg_a="composite",
)
inspection = m.assoc(
    "Проверка", "Осмотр", "При проверке на месте сохраняются данные осмотра и его снимки. Снимки принадлежат этой проверке и удаляются вместе с ней.",
    mult_a="1", mult_b="0..1", agg_a="composite",
)
part = m.assoc(
    "Проверка", "Карточка детали", "При успешном поиске артикула проверка ссылается на одну карточку каталога. Неизвестный артикул остаётся во входных данных. Одну карточку используют многие проверки.",
    mult_a="0..*", mult_b="0..1", nav_b=True,
)
reference = m.assoc(
    "Карточка детали", "Визуальный эталон", "Эталон создаётся для конкретного артикула. Карточка может существовать до загрузки эталонов.",
    mult_a="1", mult_b="0..*", agg_a="composite",
)
labeler = m.assoc(
    "Пример", "Учётная запись", "Пример может ожидать разметки. После разметки хранится ссылка на учётную запись эксперта, сохранившего текущую метку.",
    mult_a="0..*", mult_b="0..1", nav_b=True,
)
membership = m.assoc(
    "Версия выборки", "Элемент выборки", "Сформированное разбиение содержит хотя бы один элемент. Элемент принадлежит одной версии, а один пример включается в неё один раз. Материалы одного товара отнесены к одной части версии.",
    mult_a="1", mult_b="1..*", agg_a="composite",
)
example = m.assoc(
    "Элемент выборки", "Пример", "Элемент относится к одному исходному примеру и фиксирует его метку на момент формирования версии. Один пример может входить в разные версии.",
    mult_a="0..*", mult_b="1", nav_b=True,
)
test_set = m.assoc(
    "Версия модели", "Версия выборки", "Для сравнения F1 фиксируется версия выборки и используется её тестовая часть. У только что загруженных весов ссылки ещё может не быть. Один набор применим к нескольким версиям модели.",
    mult_a="0..*", mult_b="0..1", nav_b=True,
)
run = m.assoc(
    "Проверка", "Запуск модели", "В черновике запусков ещё нет. При выполнении нейросетевых этапов и повторных попытках сохраняются отдельные записи, которые удаляются вместе с проверкой.",
    mult_a="1", mult_b="0..*", agg_a="composite",
)
weights = m.assoc(
    "Запуск модели", "Версия модели", "В записи сохраняется именно версия весов, использованная при запуске. Переключение и откат модели эту ссылку не меняют.",
    mult_a="0..*", mult_b="1", nav_b=True,
)
audit = m.assoc(
    "Запись аудита", "Учётная запись", "Запись фиксирует исполнителя ручного действия. Блокировка сотрудника не удаляет историю действий.",
    mult_a="0..*", mult_b="1", nav_b=True,
)

relation_groups = [
    ("Связи сущностей проверки",
     {"Учётная запись": (255, 40), "Проверка": (255, 140), "Заключение": (255, 240),
      "Объявление": (30, 140), "Осмотр": (480, 140)},
     (ownership, verdict, listing, inspection),
     "UC2–UC4, S12. У проверки ровно один вид входных данных после заполнения: объявление или осмотр. Переход из истории создаёт новую проверку с артикулом и чек-листом, скопированными из удалённой."),
    ("Карточка детали и визуальные эталоны",
     {"Проверка": (50, 40), "Карточка детали": (50, 140), "Визуальный эталон": (50, 240)}, (part, reference),
     "UC2, UC3 и UC5. Каталог хранится независимо от пользовательских проверок. При неизвестном артикуле сравнение с эталоном конкретной детали пропускается."),
    ("Примеры и версии выборки",
     {"Учётная запись": (50, 40), "Пример": (50, 140), "Элемент выборки": (50, 240),
      "Версия выборки": (50, 340), "Версия модели": (50, 440)}, (labeler, membership, example, test_set),
     "UC6 и UC7. Элемент выборки фиксирует метку и часть разбиения 70/15/15. Для оценки качества версии модели применяется тестовая часть."),
    ("Проверка и версии моделей",
     {"Проверка": (50, 40), "Запуск модели": (50, 140), "Версия модели": (50, 240)}, (run, weights),
     "S06, S12 и S13. Связи позволяют восстановить, какие версии моделей участвовали в проверке, включая повторные запуски."),
    ("Журнал аудита и сотрудник",
     {"Запись аудита": (50, 40), "Учётная запись": (50, 140)}, (audit,),
     "UC5 и UC7. Журнал связывает ручное изменение справочника, ролей или модели с учётной записью исполнителя."),
]
overview=m.diagram("Packages","Пакеты логической модели","Классы сгруппированы по ответственности.","packages")
x=40
for k,(_,_,keys) in m.pkgs.items():
    width=max(m.cls[key].size("name")[0] for key in keys)+45
    bottom=overview.column(x+20,85,keys,gap=8,mode="name")
    overview.package(k,x,35,width,bottom-15)
    x+=width+25
for i,(title,keys,relations,doc) in enumerate(groups,1):
    d=m.diagram(f"C{i:02}",title,doc)
    d.column(50,45,keys,gap=75)
    for rel in relations:
        d.edge(rel)
for title, keys, doc in detail_groups:
    d = m.diagram(f"C{len(m.diagrams):02}", title, doc)
    d.column(50, 45, keys)
for title, positions, relations, doc in relation_groups:
    d = m.diagram(f"C{len(m.diagrams):02}", title, doc, kind="relations")
    for key, (x, y) in positions.items():
        d.place(key, x, y, mode="name")
    for rel in relations:
        d.edge(rel)
m.layout()
assert set(overview.order) == {key for d in m.diagrams if d.kind == "detail" for key in d.order}
assert {e.rel.key for d in m.diagrams if d.kind == "relations" for e in d.edges} == {
    r.key for r in m.rel_order if r.kind == "assoc"
}

prior=next(ROOT.glob("ЛР3*/01*"))
source=next(prior.glob("*.mdj"))
project=json.loads(source.read_text(encoding="utf-8-sig"))
logical=next(v for v in project["ownedElements"] if v.get("name")=="Logical View")
name="Классы оценки подлинности"
class_package = cd.mdj_package(staruml_mdj,logical,m,name,overview.doc)
logical["ownedElements"].append(class_package)
data_package = next(e for e in class_package["ownedElements"] if e["name"] == "Предметные данные")
price_type = staruml_mdj.node("UMLEnumeration", data_package, name="Оценка цены", documentation=PRICE_DOC)
price_type["literals"] = [staruml_mdj.node("UMLEnumerationLiteral", price_type, name=value) for value in PRICE_OUTCOMES]
data_package["ownedElements"].append(price_type)
card = next(e for e in data_package["ownedElements"] if e["name"] == "Карточка детали")
operation = next(op for op in card["operations"] if op["name"] == "оценить цену")
next(p for p in operation["parameters"] if p.get("direction") == "return")["type"] = staruml_mdj.ref(price_type)
model_path=HERE/"ЛР4_Классы.mdj"
dump(model_path,project)
ns={"XPD":"http://www.plasticsoftware.com/products/plastic"}
ET.register_namespace("XPD",ns["XPD"])
tree=ET.parse(next(prior.glob("*.uml")))
view=next(o for o in tree.findall(".//XPD:OBJ",ns) if o.findtext("XPD:ATTR[@name='Name']",namespaces=ns)=="Logical View")
count=view.find("XPD:ATTR[@name='#OwnedElements']",ns)
parts=[]
cd.xpd_package(view.get("guid"),m,name,overview.doc).write(parts,f"OwnedElements[{count.text}]")
fragment=ET.fromstring('<root xmlns:XPD="'+ns["XPD"]+'">'+"".join(parts)+'</root>')[0]
xpd_tag = "{"+ns["XPD"]+"}"
xdata = next(e for e in fragment.iter(xpd_tag+"OBJ") if e.get("type") == "UMLPackage"
             and e.findtext("XPD:ATTR[@name='Name']", namespaces=ns) == "Предметные данные")
xcount = xdata.find("XPD:ATTR[@name='#OwnedElements']", ns)
enum = cd.Obj("UMLEnumeration")
enum.attr("Name", "Оценка цены").attr("Documentation", PRICE_DOC).ref("Namespace", xdata.get("guid"))
enum.children("Literals", [
    cd.Obj("UMLEnumerationLiteral").attr("Name", value).ref("Enumeration", enum)
    for value in PRICE_OUTCOMES
])
enum_parts = []
enum.write(enum_parts, f"OwnedElements[{xcount.text}]")
xdata.append(ET.fromstring('<root xmlns:XPD="'+ns["XPD"]+'">'+"".join(enum_parts)+'</root>')[0])
xcount.text = str(int(xcount.text)+1)
xresult = next(e for e in xdata.iter(xpd_tag+"OBJ") if e.get("type")=="UMLParameter"
               and e.findtext("XPD:ATTR[@name='TypeExpression']",namespaces=ns)=="Оценка цены")
ET.SubElement(xresult,xpd_tag+"REF",name="Type_").text = enum.guid
view.append(fragment)
count.text=str(int(count.text)+1)
tree.write(HERE/"ЛР4_Классы.uml",encoding="utf-8",xml_declaration=True)

blocks=[]
def block(kind,text):
    blocks.append({"type":kind,"text":text})
block("h1","1 Тема")
block("p","Диаграмма классов. Тема ВКР — «Разработка программного обеспечения для оценки подлинности автозапчастей на основе методов нейросетевого анализа». Прототип рассматривает запчасти группы Volkswagen для технического обслуживания.")
block("h1","2 Задание")
block("p","Выделить классы по сценариям и автоматам ЛР1–ЛР3, сгруппировать их по пакетам, представить атрибуты и операции. Обосновать виды отношений, направление зависимостей и кратности ассоциаций. Основание — глава 4 пособия В. В. Белова и В. И. Чистяковой по UML-моделированию функциональности и поведения ПрИС.")
block("h1","3 Диаграммы классов")
docdir=LAB/"02_Документирование"
report=LAB/"04_Отчёт"
pictures=LAB/"03_Изображения"
for folder in (docdir,report,pictures/"PNG",pictures/"SVG"):
    folder.mkdir(parents=True,exist_ok=True)
_,ids,diagrams=mdj_render.load(str(model_path))
selected=[d for d in diagrams if d["_type"]=="UMLClassDiagram"]
assert len(selected)==len(m.diagrams)
notes=[]
sections = {
    "packages": ("Пакеты", []),
    "detail": ("Состав классов и зависимости по сценариям", []),
    "relations": ("Отношения между сущностями", []),
}
previous = None
for i,(dg,d) in enumerate(zip(selected,m.diagrams),1):
    issues=class_render.check(dg,ids)
    assert not issues,(d.name,issues)
    svg=class_render.render(dg,ids)
    img=f"C{i:02}.png"
    (pictures/"SVG"/(img[:-3]+"svg")).write_text(svg,encoding="utf-8")
    cairosvg.svg2png(bytestring=svg.encode(),write_to=str(pictures/"PNG"/img),scale=2)
    cap="Рисунок "+str(i)+" – "+d.name
    if previous != d.kind:
        block("h2", f"3.{list(sections).index(d.kind) + 1} {sections[d.kind][0]}")
        previous = d.kind
    blocks.append({"type":"image","path":"../03_Изображения/PNG/"+img,"caption":cap})
    table=[["Элемент","Назначение и обоснование"],["Диаграмма",d.doc+" "+cd.quantitative(d)]]
    if d is overview:
        for title,purpose,keys in m.pkgs.values():
            table.append([title,purpose+f" Классов — {len(keys)}. "+", ".join(keys)+"."])
    elif d.kind == "detail":
        for k in d.order:
            obj=m.cls[k]
            table.append([obj.name,"«"+obj.stereo+"». "+obj.doc])
            for member in obj.attrs+obj.ops:
                table.append([member.text(),member.doc])
    for e in d.edges:
        r = e.rel
        kind = r.kind_ru().capitalize()
        if r.kind == "assoc":
            title = f"{r.a} — {r.b}"
            multiplicity = f" Кратности у концов — {r.a}: {r.mult_a}, {r.b}: {r.mult_b}."
            navigation = f" Навигация от «{r.a}» к «{r.b}»." if r.nav_b else ""
            table.append([title, f"{kind}. {r.doc}{multiplicity}{navigation}"])
        else:
            table.append([f"{r.a} → {r.b}", f"{kind} «{r.stereo}». {r.doc}"])
    sections[d.kind][1].append({"type":"table","caption":f"Таблица {i} – {d.name}","rows":table})
    notes+=["## "+d.name,""]+["- **"+left+"**. "+right for left,right in table[1:]]+[""]
block("h1","4 Документирование диаграмм")
for i, (heading, tables) in enumerate(sections.values(), 1):
    block("h2", f"4.{i} {heading}")
    blocks.extend(tables)
(docdir/"Документирование_диаграмм.md").write_text("\n".join(notes),encoding="utf-8")
spec=report/"_содержание_отчёта.json"
dump(spec,{"include_title":False,"title":{"department":"Кафедра вычислительной и прикладной математики","discipline":"Проектирование программных систем","topic":"ДИАГРАММА КЛАССОВ","group":"","student":"","teacher":"","year":"2026"},"blocks":blocks})
subprocess.run(["node",str(TOOLS/"docx_report.js"),str(spec),str(report/"Отчёт_ЛР4_Диаграмма_классов.docx")],check=True)
