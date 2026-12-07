"""Excel (openpyxl) and PDF (reportlab) exports.
PDF output uses English headings: standard PDF fonts cannot shape Bengali script. Excel supports both."""
from datetime import datetime
from decimal import Decimal


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    return v


def to_excel(path, title, headers, rows, company=""):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    wb = Workbook()
    ws = wb.active
    ws.title = title[:28] or "Report"
    ws["A1"] = company
    ws["A1"].font = Font(bold=True, size=13, color="4F46E5")
    ws["A2"] = title
    ws["A2"].font = Font(bold=True, size=16)
    ws["A3"] = "Generated: " + datetime.now().strftime("%Y-%m-%d %H:%M")
    ws["A3"].font = Font(italic=True, color="64748B")
    hr = 5
    fill = PatternFill("solid", fgColor="4F46E5")
    thin = Side(style="thin", color="E2E8F0")
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=hr, column=i, value=h)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), fill
        c.alignment = Alignment(horizontal="center", vertical="center")
    for r, row in enumerate(rows, hr + 1):
        for i, v in enumerate(row, 1):
            c = ws.cell(row=r, column=i, value=_plain(v))
            c.border = Border(bottom=thin)
            if isinstance(c.value, float):
                c.number_format = "#,##0.00"
    for i, h in enumerate(headers, 1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows[:300] if i - 1 < len(r)]) + 3
        ws.column_dimensions[ws.cell(row=hr, column=i).column_letter].width = min(max(width, 10), 45)
    ws.freeze_panes = ws.cell(row=hr + 1, column=1)
    wb.save(path)


def to_pdf(path, title, headers, rows, company=""):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from xml.sax.saxutils import escape
    ss = getSampleStyleSheet()
    cell = ParagraphStyle("c", parent=ss["Normal"], fontSize=7.5, leading=9)
    head = ParagraphStyle("h", parent=ss["Normal"], fontSize=8, leading=10, textColor=colors.white, fontName="Helvetica-Bold")
    doc = SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28, title=title)
    els = [Paragraph("<font color='#4F46E5'><b>%s</b></font>" % escape(company), ss["Normal"]),
           Paragraph("<b>%s</b>" % escape(title), ss["Title"]),
           Paragraph("Generated: %s &nbsp;&nbsp; Records: %d" % (datetime.now().strftime("%Y-%m-%d %H:%M"), len(rows)), ss["Normal"]),
           Spacer(1, 10)]

    def fmt(v):
        if isinstance(v, (Decimal, float)):
            return "{:,.2f}".format(v)
        return "" if v is None else str(v)
    data = [[Paragraph(escape(str(h)), head) for h in headers]]
    for r in rows:
        data.append([Paragraph(escape(fmt(v)), cell) for v in r])
    tbl = Table(data, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    els.append(tbl)

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawRightString(landscape(A4)[0] - 28, 14, "Page %d  |  Demonstration data" % d.page)
        canvas.restoreState()
    doc.build(els, onFirstPage=footer, onLaterPages=footer)


def salary_slip_pdf(path, company, emp, pay):
    """emp: dict(code,name,department,position,email); pay: dict with money fields + period/status."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from xml.sax.saxutils import escape
    ss = getSampleStyleSheet()
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40, title="Salary Slip")
    money = lambda v: "$ {:,.2f}".format(v)
    els = [Paragraph("<font color='#4F46E5'><b>%s</b></font>" % escape(company), ss["Heading2"]),
           Paragraph("<b>SALARY SLIP</b> &mdash; %s" % escape(pay["period"]), ss["Title"]), Spacer(1, 6)]
    info = Table([["Employee", emp["name"], "Employee ID", emp["code"]],
                  ["Department", emp["department"], "Position", emp["position"]],
                  ["Payment status", pay["status"], "Paid on", str(pay.get("paid_on") or "-")]], colWidths=[85, 160, 85, 160])
    info.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
                              ("TEXTCOLOR", (2, 0), (2, -1), colors.grey), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    els += [info, Spacer(1, 14)]
    rows = [["Description", "Amount (USD)"], ["Basic Salary", money(pay["basic"])], ["Allowances", money(pay["allowances"])],
            ["Bonus", money(pay["bonus"])], ["Deductions", "- " + money(pay["deductions"])], ["NET SALARY", money(pay["net"])]]
    tbl = Table(rows, colWidths=[330, 160])
    tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                             ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                             ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E0E7FF")), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                             ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")), ("TOPPADDING", (0, 0), (-1, -1), 7),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    els += [tbl, Spacer(1, 22), Paragraph("Computed as: Net = Basic + Allowances + Bonus - Deductions. "
                                          "This slip contains fictional demonstration data.", ss["Italic"])]
    doc.build(els)
