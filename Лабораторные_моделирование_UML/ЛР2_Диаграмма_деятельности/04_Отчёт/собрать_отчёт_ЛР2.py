"""Сборка отчёта ЛР2 «Диаграмма деятельности» (docx).

Тексты документирования берутся из модели (01_Модель/модель_ЛР2.py — те же, что в Documentation
проекта StarUML), рисунки — из 03_Изображения. Безальтернативные переходы без надписей в отчёте
сгруппированы по диаграмме; в модели у каждого перехода своё пояснение.
Запуск: python -I собрать_отчёт_ЛР2.py
"""
import json
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
TOOLS = os.path.join(LAB, "..", "_инструменты")
sys.path.insert(0, os.path.join(LAB, "01_Модель"))
import модель_ЛР2 as m  # noqa: E402

IMAGES = ["A01_Регистрация_и_вход", "A02_Вход_по_email", "A03_Удалённая_проверка", "A04_Анализ_текста",
          "A05_Формирование_вердикта", "A06_Проверка_на_месте", "A07_Анализ_упаковки", "A08_Анализ_детали",
          "A09_Работа_с_историей", "A10_База_знаний", "A11_Разметка_датасета", "A12_Администрирование",
          "A13_Обновление_модели"]
MAIN = {"uc1", "uc2", "uc3", "uc4", "uc5", "uc6", "uc7"}
# Данные титула — вписать
STUDENT, GROUP, TEACHER = "", "", ""


def caption(a):
    kind = "варианта использования" if a.key in MAIN else "деятельности"
    return f"Алгоритм реализации {kind} «{a.name}»"


def png_size(path):
    with open(path, "rb") as f:
        return struct.unpack(">II", f.read(24)[16:24])


def node_ref(a, k):
    n = a.nodes[k]
    if n.kind == "initial":
        return "начальное состояние"
    if n.kind == "final":
        return "конечное состояние"
    if n.kind == "decision":
        return "узел слияния" if m._is_merge(a, k) else "узел решения"
    return f"«{n.label(m.ACTS)}»"


def doc_table(n, a):
    """Документирование одной диаграммы — таблица «элемент | пояснение» (12 pt, как таблицы потоков ЛР1)."""
    rows = [["Диаграмма", f"{a.diagram}. {a.doc} {m.activity.quantitative(a)}"],
            ["Разделы активности", [f"«{nm}» — {d.split(': ', 1)[-1]}" for (nm, _), d in zip(a.lanes, a.lane_docs)]]]
    for nd in a.order:
        if nd.kind == "action":
            kind = "ссылка на деятельность" if nd.call else "состояние действия"
            rows.append([f"«{nd.label(m.ACTS)}»", f"{kind[0].upper() + kind[1:]}. {nd.doc}"])
    dec = [nd.doc.split(": ", 1)[-1] for nd in a.order if nd.kind == "decision" and not m._is_merge(a, nd.key)]
    mer = [nd.doc.split(": ", 1)[-1] for nd in a.order if nd.kind == "decision" and m._is_merge(a, nd.key)]
    fin = [nd.doc.split(": ", 1)[-1] for nd in a.order if nd.kind == "final"]
    if dec:
        rows.append(["Узлы решения", dec])
    if mer:
        rows.append(["Узлы слияния", mer + ["Слияние выполняет узел Decision: у состояния действия один вход."]])
    rows.append(["Начальное и конечные состояния",
                 ["Начальное состояние — начало выполнения деятельности."] + [f"Конечное состояние — {t}" for t in fin]])
    plain = [f for f in a.flows if not f.text]
    if plain:
        pairs = "; ".join(f"{node_ref(a, f.a)} → {node_ref(a, f.b)}" for f in plain)
        rows.append(["Переходы без надписей",
                     f"{pairs}. Надписей нет: переход осуществляется по завершению деятельности (из начального "
                     f"состояния — сразу при запуске, из узла слияния — безусловно) и является безальтернативным."])
    guarded = []
    for nd in a.order:
        outs = [f for f in a.flows if f.a == nd.key and f.guard and not f.trigger]
        if outs:
            br = ", ".join(f"[{f.guard}] → {node_ref(a, f.b)}" for f in outs)
            guarded.append(f"Из узла решения ({nd.doc.split(': ', 1)[-1].rstrip('.')}): {br}.")
    if guarded:
        rows.append(["Переходы со сторожевыми условиями",
                     guarded + ["Переход выполняется при истинности своего условия, по [else] — если не выполнено ни "
                                "одно из остальных; триггерные события не нужны: решение принимается сразу по "
                                "завершении предыдущей деятельности."]])
    trig = [f"{node_ref(a, f.a)} → {node_ref(a, f.b)}: событие «{f.trigger}»" for f in a.flows if f.trigger]
    if trig:
        rows.append(["Переходы по триггерным событиям",
                     trig + ["Исходная деятельность — ожидание действия пользователя или внешнего события, она "
                             "завершается указанным событием; сторожевое условие и действие на переходе не нужны."]])
    return {"type": "table", "caption": f"Таблица {n} – Документирование диаграммы «{caption(a)}»", "rows": rows}


def build_blocks():
    m.autodoc()
    drawn = [a for a in m.ACTS.values() if a.lanes]
    assert len(drawn) == len(IMAGES), (len(drawn), len(IMAGES))
    B = [{"type": "h1", "text": "1 Тема"},
         {"type": "p", "text": "Диаграмма деятельности. Предметная область — программное обеспечение для оценки "
                               "подлинности автозапчастей на основе методов нейросетевого анализа (тема выпускной "
                               "квалификационной работы)."},
         {"type": "h1", "text": "2 Задание"},
         {"type": "p", "text": "Для проектируемой системы необходимо:"},
         {"type": "bullets", "items": [
             "построить диаграммы деятельности для каждого варианта использования, представленного на диаграмме "
             "первого уровня;",
             "построить диаграммы деятельности, реализующие ссылки на деятельности (узлы SubactivityState), "
             "содержащиеся в диаграммах реализации вариантов использования;",
             "осуществить документирование всех диаграмм и всех их элементов в секции Documentation;",
             "поместить документирование всех диаграмм и их элементов в отчёт."]},
         {"type": "p", "text": f"Модель построена в StarUML (файл проекта ЛР2_Деятельность.mdj, в нём же модель ЛР1). "
                               f"Деятельности размещены в представлении Logical View: {len(m.ACTS)} деятельностей, из "
                               f"них {len(drawn)} представлены диаграммами — {len(MAIN)} алгоритмов реализации вариантов "
                               f"использования основной диаграммы и {len(drawn) - len(MAIN)} алгоритмов деятельностей, на "
                               f"которые ссылаются узлы-ссылки; алгоритмы остальных вызываемых деятельностей просты и "
                               f"описаны текстом. Раздел активности «Система» объединяет серверную и клиентскую части "
                               f"системы."}]
    B.append({"type": "h1", "text": "3 Диаграммы деятельности"})
    for i, (a, img) in enumerate(zip(drawn, IMAGES), start=1):
        path = os.path.join(LAB, "03_Изображения", "PNG", img + ".png")
        w, h = png_size(path)
        B.append({"type": "image", "path": os.path.join("..", "03_Изображения", "PNG", img + ".png"),
                  "caption": f"Рисунок {i} – {caption(a)}", "landscape": w > h * 1.1})
    B.append({"type": "h1", "text": "4 Документирование диаграмм"})
    B.append({"type": "p", "text": "Тексты документирования совпадают с секциями Documentation элементов модели; в "
                                   "модели у каждого перехода своё обоснование надписей, в таблицах однотипные "
                                   "обоснования сгруппированы."})
    for i, a in enumerate(drawn, start=1):
        B.append(doc_table(i, a))
    B.append({"type": "h1", "text": "5 Деятельности без собственных диаграмм"})
    B.append({"type": "p", "text": "Алгоритмы следующих деятельностей, на которые ссылаются узлы-ссылки, семантически "
                                   "просты и полностью раскрыты в их описании, поэтому отдельные диаграммы реализации "
                                   "не приводятся."})
    B.append({"type": "table", "caption": f"Таблица {len(drawn) + 1} – Деятельности без собственных диаграмм",
              "rows": [[f"«{a.name}»", a.doc.replace(" " + m.SIMPLE, "")] for a in m.ACTS.values() if not a.lanes]})
    return B


if __name__ == "__main__":
    content = {
        "title": {"department": "Кафедра вычислительной и прикладной математики",
                  "topic": "ДИАГРАММА ДЕЯТЕЛЬНОСТИ",
                  "discipline": "Проектирование программных систем",
                  "group": GROUP, "student": STUDENT, "teacher": TEACHER, "year": "2026"},
        "blocks": build_blocks(),
    }
    js = os.path.join(HERE, "_содержание_отчёта.json")
    with open(js, "w", encoding="utf-8") as f:
        json.dump(content, f, ensure_ascii=False, indent=1)
    out = os.path.join(HERE, "Отчёт_ЛР2_Диаграмма_деятельности.docx")
    subprocess.run(["node", os.path.join(TOOLS, "docx_report.js"), js, out], check=True, cwd=TOOLS)
