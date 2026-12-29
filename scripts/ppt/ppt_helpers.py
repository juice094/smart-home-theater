"""PPT generation helpers - minimal styling functions."""

from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

# Colors
G = RGBColor(0xD4, 0xA8, 0x53)  # gold
D = RGBColor(0x0D, 0x0A, 0x0A)  # dark bg
W = RGBColor(0xF5, 0xE6, 0xD3)  # warm white
R = RGBColor(0xC0, 0x39, 0x2B)  # red accent
T = RGBColor(0x1A, 0x5F, 0x7A)  # teal
GR = RGBColor(0x88, 0x88, 0x88)  # gray
LG = RGBColor(0xBB, 0xBB, 0xBB)  # light gray
CD = RGBColor(0x1A, 0x12, 0x10)  # card bg
GN = RGBColor(0x27, 0xAE, 0x60)  # green


def dk(slide):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = D


def pn(slide, n):
    tb = slide.shapes.add_textbox(Inches(8.8), Inches(7.0), Inches(1), Inches(0.35))
    p = tb.text_frame.paragraphs[0]
    p.text = str(n)
    p.font.size = Pt(10)
    p.font.color.rgb = GR
    p.alignment = PP_ALIGN.RIGHT


def gline(slide, x, y, w):
    ln = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Pt(2))
    ln.fill.solid()
    ln.fill.fore_color.rgb = G
    ln.line.fill.background()


def TX(slide, x, y, w, h, txt, sz=18, cl=W, bd=False, al=PP_ALIGN.LEFT):  # noqa: N802
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = txt
    p.font.size = Pt(sz)
    p.font.color.rgb = cl
    p.font.bold = bd
    p.alignment = al
    return tf


def BL(tf, txt, sz=16, cl=LG):  # noqa: N802
    p = tf.add_paragraph()
    p.text = txt
    p.font.size = Pt(sz)
    p.font.color.rgb = cl
    return p


def card(slide, x, y, w, h, title, val):
    bx = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    bx.fill.solid()
    bx.fill.fore_color.rgb = CD
    bx.line.color.rgb = G
    bx.line.width = Pt(0.5)
    TX(slide, x + 0.15, y + 0.1, w - 0.3, 0.4, title, 10, GR)
    TX(slide, x + 0.15, y + 0.4, w - 0.3, 0.5, str(val), 24, G, True)


def make_cover(prs, title, sub, num):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    dk(s)
    gline(s, 1.5, 2.8, 7)
    TX(s, 1.5, 2.3, 7, 1.2, title, 42, G, True)
    TX(s, 1.5, 3.5, 7, 0.8, sub, 18, LG)
    TX(s, 1.5, 4.8, 7, 0.5, "甘肃农业大学 信息科学技术学院", 14, GR)
    TX(s, 1.5, 5.2, 7, 0.5, "数据科学与大数据技术 · 课程设计答辩", 14, GR)
    pn(s, num)


def make_section(prs, title, bullets, num):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    dk(s)
    gline(s, 0.8, 0.8, 3)
    TX(s, 0.8, 0.5, 8, 0.8, title, 28, G, True)
    tf = TX(s, 0.8, 1.6, 8.5, 5.0, "", 18)
    for b in bullets:
        BL(tf, b, 17, W)
    pn(s, num)


def make_twocol(prs, title, lt, li, rt, ri, num):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    dk(s)
    gline(s, 0.8, 0.8, 3)
    TX(s, 0.8, 0.5, 8, 0.8, title, 26, G, True)
    TX(s, 0.8, 1.5, 4, 0.5, lt, 20, T, True)
    tf = TX(s, 0.8, 2.1, 4, 4.5, "", 15)
    for item in li:
        BL(tf, item, 15, W)
    TX(s, 5.2, 1.5, 4, 0.5, rt, 20, R, True)
    tf2 = TX(s, 5.2, 2.1, 4, 4.5, "", 15)
    for item in ri:
        BL(tf2, item, 15, W)
    pn(s, num)


def make_code(prs, title, code, num):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    dk(s)
    gline(s, 0.8, 0.8, 3)
    TX(s, 0.8, 0.5, 8, 0.8, title, 26, G, True)
    tb = s.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(8.5), Inches(5.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = code
    p.font.size = Pt(13)
    p.font.color.rgb = W
    p.font.name = "Consolas"
    pn(s, num)


def make_end(prs, num):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    dk(s)
    gline(s, 3, 3.2, 4)
    TX(s, 2, 2.5, 6, 1, "THANK YOU", 48, G, True, PP_ALIGN.CENTER)
    TX(s, 2, 3.5, 6, 0.8, "谢谢聊听 · 请各位老师批评指正", 20, W, False, PP_ALIGN.CENTER)
    TX(s, 2, 4.8, 6, 0.5, "甘肃农业大学 信息科学技术学院", 14, GR, False, PP_ALIGN.CENTER)
    TX(s, 2, 5.2, 6, 0.5, "数据科学与大数据技术", 14, GR, False, PP_ALIGN.CENTER)
    pn(s, num)


def make_kpi_slide(prs, title, kpis, num):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    dk(s)
    gline(s, 0.8, 0.8, 3)
    TX(s, 0.8, 0.5, 8, 0.8, title, 26, G, True)
    for i, (label, val) in enumerate(kpis):
        col = i % 4
        row = i // 4
        card(s, 0.8 + col * 2.2, 1.5 + row * 1.4, 2.0, 1.2, label, val)
    pn(s, num)
