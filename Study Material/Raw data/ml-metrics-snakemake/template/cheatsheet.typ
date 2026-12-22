// 16:9 pages for on-screen reading. All content comes from build/<lang>/content.json.
#let root = "/build/" + sys.inputs.lang
#let data = json(root + "/content.json")
#let ui = data.ui
#let ink = rgb("#1B1F24")
#let quiet = rgb("#59616B")
#let blue = rgb("#0072B2")
#let light = rgb("#BBD9EA")
#let unused = rgb("#F0F1F3")
#let border = rgb("#CDD2D8")

#set document(title: ui.document, date: none)
#set page(width: 320mm, height: 180mm, margin: (x: 10mm, top: 6mm, bottom: 5mm))
#set text(font: "Inter", size: 9pt, fill: ink, lang: ui.lang, region: ui.region)
#set par(leading: 0.5em, spacing: 0.65em)
#show math.equation: set text(size: 11pt)
#show heading: set text(size: 18pt, weight: "bold")

#let cards = data.pages.map(p => p.cards).flatten()
#let tabs = (data.guide, ..data.pages, data.summary).map(p => (number: p.number, tab: p.tab))
#let names = cards.map(c => (c.id, c.name)).to-dict() + ui.short

#let figure-of(id, w, h, alt) = image(root + "/figures/" + id + ".svg", width: w, height: h, alt: alt)
#let math-of(s) = eval(s, mode: "math")
#let go(id, body) = link(label(id), text(fill: blue, weight: "semibold", body))

// Stop the build when a box does not fit, instead of clipping its text.
#let box-of(name, body) = block(width: 100%, height: 100%, stroke: 0.6pt + border, radius: 2mm, inset: (x: 4mm, y: 3mm),
  layout(size => {
    let need = measure(block(width: size.width, body)).height
    assert(need <= size.height, message: name + " needs " + repr(need) + " of " + repr(size.height))
    block(width: 100%, height: 100%, body)
  }))
// Shrink a wide formula to the card, but never below 75%.
#let fit(name, body) = layout(size => {
  let w = measure(body).width
  let f = calc.min(1, size.width / w)
  assert(f >= 0.75, message: name + ": formula too wide, factor " + repr(f))
  align(center + horizon, scale(f * 100%, reflow: true, body))
})
#let head(name, aliases, range) = grid(columns: (1fr, auto), column-gutter: 3mm, align: (left + bottom, right + bottom),
  [#text(13pt, weight: "bold", name) #h(1mm) #text(8.5pt, fill: quiet, aliases)],
  text(8.5pt, fill: quiet, range))
#let key(color, body) = [#box(width: 3.2mm, height: 3.2mm, radius: 0.6mm, fill: color, baseline: 0.5mm) #body]

#let card(c) = [#box-of(c.name)[
  #head(c.name, c.aliases, c.range)
  #text(fill: blue, weight: "semibold", c.question)
  #v(1.5mm, weak: true)
  #figure-of(c.id, 88mm, 27mm, ui.figure + c.name)
  #block(height: 10mm, width: 100%, fit(c.name, if c.at("separate", default: false) {
    $ display(#math-of(c.formula)) quad display(#math-of(c.worked)) $
  } else {
    $ display(#math-of(c.formula)) = display(#math-of(c.worked)) $
  }))
  #strong(ui.use) #c.use

  #strong(ui.caution) #c.caution
  #v(1fr)
  #v(1.5mm) // smallest gap accepted above the code line
  #text(9.5pt, fill: quiet, raw(c.code))
]#label(c.id)]

#let panel(p) = [#box-of(p.title)[
  #head(p.title, "", "")
  #text(fill: blue, weight: "semibold", p.question)
  #v(1fr)
  #figure-of(p.figure, 88mm, 50mm, ui.figure + p.title)
  #v(1fr)
  #p.note
]#label(p.figure)]

#let sheet(p, right-side, body) = {
  if p.number > 1 { pagebreak() }
  grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
    [#box[#heading(p.title)#label("page-" + str(p.number))] #h(3mm) #text(11pt, fill: quiet, p.subtitle)], right-side)
  v(3mm, weak: true)
  block(height: 1fr, width: 100%, body)
  v(2mm, weak: true)
  text(8pt, fill: quiet, grid(columns: (1fr, auto), p.footer.split("   ").join(h(3mm)),
    tabs.map(t => if t.number == p.number { text(fill: ink, weight: "bold", str(t.number)) }
      else { link(label("page-" + str(t.number)), text(fill: blue, str(t.number))) }).join(h(3mm))))
}
#let six(..items) = grid(columns: (1fr,) * 3, rows: (1fr,) * 2, gutter: 3.5mm, ..items)
#let legend(p) = if "legend" in p {
  [#p.legend: #h(1mm) #key(blue, ui.numerator) #h(4mm) #key(light, ui.denominator) #h(4mm) #key(unused, ui.unused)]
}

// Page 1: guide
#sheet(data.guide, none, six(..data.guide.boxes.map(b => box-of(b.title)[
  #head(b.title, "", b.where)
  #v(2.5mm, weak: true)
  #set text(10pt)
  #set block(spacing: 0mm)
  #for r in b.rows {
    block(width: 100%, inset: (y: 2.65mm), stroke: (top: 0.5pt + border),
      grid(columns: (1fr, auto), column-gutter: 2mm, r.when, r.ids.map(i => go(i, names.at(i))).join([, ])))
  }
  #if "note" in b [#v(1fr) #block(fill: unused, radius: 1.5mm, inset: 3mm, width: 100%, b.note)]
])))

// Pages 2 to 7: cards
#for p in data.pages {
  sheet(p, legend(p), six(..if "panel" in p { (panel(p.panel),) }, ..p.cards.map(card)))
}

// Page 8: mistakes and summary table
#let func(c) = {
  let m = c.code.match(regex("[a-z0-9_]+(_score|_loss|_corrcoef|_error)\("))
  if m == none { text(fill: quiet, ui.formula) }
  else { raw(m.text.slice(0, -1) + if "pos_label=0" in c.code { ", pos_label=0" } else { "" }) }
}
#sheet(data.summary, none, {
  grid(columns: (1fr,) * 4, column-gutter: 3.5mm, row-gutter: 3mm,
    ..data.summary.mistakes.map(m => block(width: 100%, height: 17mm, fill: unused, radius: 2mm, inset: 3mm, layout(size => {
      let body = [#text(9.5pt, weight: "bold")[✗ #m.bad]

        ✓ #m.good]
      assert(measure(block(width: size.width, body)).height <= size.height, message: m.bad + ": too long")
      body
    }))))
  v(4mm, weak: true)
  let size = calc.ceil(cards.len() / 3)
  grid(columns: (1fr,) * 3, column-gutter: 7mm, ..cards.chunks(size).map(part =>
    table(columns: (1fr, 17.5mm, 43.5mm), stroke: (x, y) => (bottom: 0.5pt + border), inset: (x: 0.3mm, y: 2.65mm), align: left + horizon,
      table.header(..ui.table.map(t => text(8.5pt, weight: "bold", t))),
      ..part.map(c => (go(c.id, if c.id == "npv" { ui.npv_row } else { c.name }), c.range, text(8.5pt, func(c)))).flatten())))
  v(1fr)
  text(8.5pt)[#strong(ui.sources) #h(2mm) #data.summary.references.map(r => link(r.url, text(fill: blue, r.text))).join(h(4mm))]
})

#context assert(counter(page).final().first() == tabs.len(), message: "a page overflowed")
