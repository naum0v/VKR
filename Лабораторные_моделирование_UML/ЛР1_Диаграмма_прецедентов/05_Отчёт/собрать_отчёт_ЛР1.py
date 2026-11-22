"""Сборка отчёта ЛР1 «Диаграмма прецедентов» (docx).

Тексты документирования берутся из модели StarUML (01_Модель/ЛР1_Прецеденты.mdj),
сценарии и потоки — из 03_Сценарии/потоки_ЛР1.py, рисунки — из 04_Изображения.
Запуск: python -I собрать_отчёт_ЛР1.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
TOOLS = os.path.join(LAB, "..", "_инструменты")
sys.path.insert(0, os.path.join(LAB, "03_Сценарии"))
import потоки_ЛР1 as flows  # noqa: E402

IMAGES = ["D1_Основная", "D2_Регистрация_и_вход", "D3_Удалённая_проверка", "D4_Проверка_на_месте",
          "D5_Работа_с_историей", "D6_База_знаний", "D7_Разметка_датасета", "D8_Администрирование_системы"]
ORDER = list(range(len(IMAGES)))
# Данные титула — вписать
STUDENT, GROUP, TEACHER = "", "", ""
TOPIC = ("программное обеспечение для оценки подлинности автозапчастей на основе методов нейросетевого "
         "анализа (тема выпускной квалификационной работы)")


def load_model():
    project = json.load(open(os.path.join(LAB, "01_Модель", "ЛР1_Прецеденты.mdj"), encoding="utf-8"))
    ids, diagrams = {}, []

    def walk(o):
        if isinstance(o, dict):
            if "_id" in o:
                ids[o["_id"]] = o
            if o.get("_type") == "UMLUseCaseDiagram":
                diagrams.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(project)
    return ids, diagrams


def diagram_members(d, ids):
    actors, ucs, rels = [], [], []
    for v in d.get("ownedViews", []):
        m = ids.get(v["model"]["$ref"]) if v.get("model") else None
        if not m:
            continue
        t = m["_type"]
        if t in ("UMLActor", "UMLClass") and m not in actors:
            actors.append(m)
        elif t == "UMLUseCase" and m not in ucs:
            ucs.append(m)
        elif t in ("UMLAssociation", "UMLInclude", "UMLExtend", "UMLGeneralization") and m not in rels:
            rels.append(m)
    return actors, ucs, rels


def build_blocks():
    ids, diagrams = load_model()
    pairs = [(diagrams[k], IMAGES[k]) for k in ORDER]
    diagrams = [d for d, _ in pairs]
    B = []
    B += [{"type": "h1", "text": "1 Тема"},
          {"type": "p", "text": "Диаграмма прецедентов (вариантов использования). Предметная область — " + TOPIC + "."}]
    B += [{"type": "h1", "text": "2 Задание"},
          {"type": "p", "text": "Для проектируемой системы необходимо:"},
          {"type": "bullets", "items": [
              "построить диаграмму вариантов использования первого уровня — основную диаграмму;",
              "построить диаграммы декомпозиции вариантов использования, представленных на основной диаграмме;",
              "выполнить документирование всех диаграмм и всех их элементов в секции Documentation;",
              "составить текстовые описания сценариев использования системы каждым из акторов и описания "
              "потоков реализации прецедентов;",
              "поместить документирование и описания алгоритмов реализации в отчёт."]},
          {"type": "p", "text": "Модель построена в StarUML (файл проекта ЛР1_Прецеденты.mdj). Система проверяет "
                                "подлинность запчасти на трёх уровнях: контекстном (артикул, цена, текст объявления), "
                                "упаковочном (полиграфия, наклейка Tested.Genuine) и компонентном (сама деталь, защита "
                                "от «пересорта»); прототип — запчасти Volkswagen, Skoda, Audi для технического "
                                "обслуживания. Сотрудники — эксперт и администратор — являются частью системы и "
                                "показаны работниками (классами со стереотипом «worker»)."}]

    # 3 диаграммы
    B.append({"type": "h1", "text": "3 Диаграммы вариантов использования", "with_next_landscape": True})
    for i, (d, img) in enumerate(pairs, start=1):
        B.append({"type": "image", "path": os.path.join("..", "04_Изображения", "PNG", img + ".png"),
                  "caption": f"Рисунок {i} – {d['name']}", "landscape": True})

    # 4 документирование
    B.append({"type": "h1", "text": "4 Документирование диаграмм"})
    described = {}  # id элемента -> пункт, где он описан
    for i, d in enumerate(diagrams, start=1):
        actors, ucs, rels = diagram_members(d, ids)
        B.append({"type": "h2", "text": f"4.{i} {d['name']}"})
        B.append({"type": "p", "text": "Документирование диаграммы. " + d.get("documentation", "")})
        B.append({"type": "p", "text": "Характеристика акторов.", "bold": True, "keepNext": True})
        for a in actors:
            if a["_id"] in described:
                B.append({"type": "p", "text": f"«{a['name']}» — описан выше (п. {described[a['_id']]})."})
            else:
                kind = "работник системы, стереотип «worker»" if a["_type"] == "UMLClass" else "актор"
                B.append({"type": "p", "text": f"«{a['name']}» ({kind}) — {a.get('documentation', '')}"})
                described[a["_id"]] = f"4.{i}"
        B.append({"type": "p", "text": "Характеристика прецедентов.", "bold": True, "keepNext": True})
        for u in ucs:
            if u["_id"] in described and described[u["_id"]] == "4.1":
                B.append({"type": "p", "text": f"«{u['name']}» — базисный прецедент, описан в п. 4.1; на диаграмме "
                                               f"декомпозиции является её логическим центром."})
            elif u["_id"] in described:
                B.append({"type": "p", "text": f"«{u['name']}» — описан выше (п. {described[u['_id']]})."})
            else:
                eps = [e["name"] for e in u.get("extensionPoints", [])]
                tail = f" Точки расширения: {', '.join(eps)}." if eps else ""
                B.append({"type": "p", "text": f"«{u['name']}» — {u.get('documentation', '')}{tail}"})
                described[u["_id"]] = f"4.{i}"
        B.append({"type": "p", "text": "Характеристика отношений.", "bold": True, "keepNext": True})
        for r in rels:
            if r["_id"] in described:
                continue
            B.append({"type": "p", "text": r.get("documentation", "")})
            described[r["_id"]] = f"4.{i}"

    # 5 сценарии и 6 потоки
    n = 0
    B.append({"type": "h1", "text": "5 Сценарии использования системы акторами"})
    for t in flows.SCENARIOS:
        n += 1
        B.append({"type": "table", "caption": f"Таблица {n} – {t['caption']}",
                  "rows": [[f, t[f]] for f in flows.FIELDS]})
    B.append({"type": "h1", "text": "6 Описания потоков реализации прецедентов"})
    for t in flows.FLOWS:
        n += 1
        B.append({"type": "table", "caption": f"Таблица {n} – {t['caption']}",
                  "rows": [[f, t[f]] for f in flows.FIELDS]})
    return B


if __name__ == "__main__":
    content = {
        "title": {"department": "Кафедра вычислительной и прикладной математики",
                  "topic": "ДИАГРАММА ПРЕЦЕДЕНТОВ",
                  "discipline": "Проектирование программных систем",
                  "group": GROUP, "student": STUDENT, "teacher": TEACHER, "year": "2026"},
        "blocks": build_blocks(),
    }
    js = os.path.join(HERE, "_содержание_отчёта.json")
    with open(js, "w", encoding="utf-8") as f:
        json.dump(content, f, ensure_ascii=False, indent=1)
    out = os.path.join(HERE, "Отчёт_ЛР1_Диаграмма_прецедентов.docx")
    subprocess.run(["node", os.path.join(TOOLS, "docx_report.js"), js, out], check=True, cwd=TOOLS)
