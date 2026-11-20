/* ◧ INFOGRAPHICS · Bonds & Credit — pictures for the rating guide, the issuer-page guide and the Sovereign debt
   pages (rollout lane ig-sites, 2026-11-20). Passes on top of the kit in web/infographics.js, a byte-identical copy
   of the Cockpit's (sp500-dashboard/tests/test_ig_sites.py guards the copy). Hook-in only: reads what guide.js,
   sovereign.js and tip_cards.js already rendered and never edits those modules. Numbers come from the page; the
   rating-guide strips use the guide's own worked numbers. Remove the ig_bonds script tag + css link in
   index.html to undo this file alone. */
(function () {
  'use strict';
  var IG = window.IG;
  if (!IG || !IG.pass) return;
  var esc = IG.esc, num = IG.num, sg = IG.sg, flow = IG.flow, fig = IG.fig;

  function txt(el) { return el ? el.textContent.replace(/\s+/g, ' ').trim() : ''; }
  function fx(v, d) { return (v == null || !isFinite(v)) ? '—' : v.toFixed(d == null ? 1 : d); }
  function neg(h) { return '<span class="neg">' + h + '</span>'; }
  function pos(h) { return '<span class="pos">' + h + '</span>'; }
  /* a heading block tip_cards.js folded into <details class="tcb-sub"> (summary <b> = the old <h4>) */
  function sub(sec, re) {
    return [].slice.call(sec.querySelectorAll('details.tcb-sub')).filter(function (d) {
      return re.test(txt(d.querySelector('summary b')));
    })[0] || null;
  }
  function body(d) { return d ? d.querySelector('.tcb-sub-body') || d : null; }
  function once(host, cls) { return host && host.querySelector('.' + cls); }
  /* plain bars with the number in its own column, never printed over a coloured bar (the kit's IG.bars prints the
     number on the bar, unreadable on skins with a dark accent): rows {k, v, lab, dash, tag} · max = full width */
  function hbars(rows, max) {
    max = max || Math.max.apply(null, rows.map(function (r) { return Math.abs(r.v || 0); }).concat([1e-9]));
    return '<div class="igb-hb">' + rows.map(function (r) {
      var w = Math.max(0.6, Math.min(100, Math.abs(r.v || 0) / max * 100));
      return '<div class="igb-hbr"><span class="igb-hbk">' + r.k + '</span><span class="igb-hbt"><i class="' + (r.dash ? 'igb-dash' : '') + '" style="width:' + w.toFixed(2) + '%"></i></span>'
        + '<span class="igb-hbv">' + r.lab + (r.tag ? ' <span class="igb-hbtag">' + r.tag + '</span>' : '') + '</span></div>';
    }).join('') + '</div>';
  }

  /* ═══ 1 · About ▸ Reading a bond rating ═══
     (a) the ladder with the one line that matters (BBB−/Baa3 | BB+/Ba1);
     (b) the guide's worked example as two sums per notch: default × loss = expected loss, spread − loss = pay for risk;
     (c) today's median spread for each junk notch as ticks on one spread meter, with the 250 bp example as the dot. */
  function ladder() {
    var rungs = ['AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'CCC–C', 'D'];
    var tones = ['posl', 'posl', 'posl', 'posl', 'negl', 'negl', 'neg', 'neg'];
    var bands = rungs.map(function (r, i) { return { to: i + 1, label: r, tone: tones[i] }; });
    return fig('BBB−/Baa3 is the last <b>investment-grade</b> rung and BB+/Ba1 the first <b>high-yield</b> (“junk”) one. Crossing that line, not one more notch, changes who may own the bond.',
      IG.meter({ k: 'The ladder, safest to riskiest <small>— the orange line is the one that drives index membership and forced selling</small>',
        min: 0, max: 8, bands: bands, marks: [{ v: 4, label: '' }], lo: '◀ investment grade', hi: 'high yield ▶', cls: 'igb-ladder' }),
      { cls: 'igb-fig' });
  }
  function worked(d) {
    var p = body(d).querySelector('p'), t = txt(p);
    var a = t.match(/A\s+(\w+)\s+bond quoted at a\s+(\d+)\s*bp/i);
    var b = t.match(/([\d.]+)%\s*annual default\s*×\s*~?([\d.]+)%/i);
    var c = t.match(/At\s+(\w+)\s+the arithmetic[^:]*:\s*([\d.]+)%\s*×\s*([\d.]+)%/i);
    var e = t.match(/a\s+\w+\s+bond at\s+(\d+)\s*bp/i);
    if (!a || !b || !c || !e) return '';
    var n1 = a[1], s1 = +a[2], pd1 = +b[1], lg1 = +b[2], n2 = c[1], pd2 = +c[2], lg2 = +c[3], s2 = +e[1];
    var el1 = pd1 * lg1, el2 = pd2 * lg2, pr1 = s1 - el1, pr2 = s2 - el2;      // % × % = bp (0.6% × 60% = 0.36% = 36 bp)
    function rows(n, pd, lg, el, s, pr) {
      return flow([{ k: 'Default chance a year', v: fx(pd, 1) + '%' }, '×', { k: 'Lost if it defaults', v: fx(lg, 0) + '%' }, '=',
        { k: 'Expected loss', v: fx(el, 0) + ' bp', s: 'a year, on average' }], { lead: '<b>' + esc(n) + '</b>' })
        + flow([{ k: esc(n) + ' bond’s spread', v: fx(s, 0) + ' bp' }, '−', { k: 'Expected loss', v: fx(el, 0) + ' bp' }, '=',
          { k: 'Paid for risk', v: fx(pr, 0) + ' bp', s: fx(pr / s * 100, 0) + '% of the spread' }], { lead: '<b>' + esc(n) + '</b>' });
    }
    /* today's medians for the same two notches, from the chips the guide prints */
    var med = {};
    [].slice.call(body(d).querySelectorAll('.tchip')).forEach(function (ch) { med[txt(ch.querySelector('b'))] = num(txt(ch).replace(txt(ch.querySelector('b')), '')); });
    var today = (med[n1] != null && med[n2] != null)
      ? '<div class="ig-sub">At today’s medians (3–7y): ' + esc(n1) + ' <b>' + fx(med[n1], 0) + ' bp</b> − ' + fx(el1, 0) + ' = <b>' + fx(med[n1] - el1, 0) + ' bp</b> for risk; '
        + esc(n2) + ' <b>' + fx(med[n2], 0) + ' bp</b> − ' + fx(el2, 0) + ' = <b>' + fx(med[n2] - el2, 0) + ' bp</b>.</div>' : '';
    return fig('Two sums per notch, in the guide’s own numbers. <b>Expected loss</b> = how much a year defaults cost on average; the rest of the spread pays for price swings, thin trading and downgrade risk.',
      '<div class="igb-rows">' + rows(n1, pd1, lg1, el1, s1, pr1) + rows(n2, pd2, lg2, el2, s2, pr2) + '</div>' + today, { cls: 'igb-fig' })
      + spreadMeter(d, s1, n1, n2);
  }
  function spreadMeter(d, ex, n1, n2) {
    var chips = [].slice.call(body(d).querySelectorAll('.tchip')).map(function (ch) {
      var l = txt(ch.querySelector('b')), rest = txt(ch).replace(l, '');
      return { l: l, v: num(rest), n: num((rest.match(/\((\d[\d,]*)\)/) || [])[1]) };
    }).filter(function (c) { return c.v != null; });
    if (chips.length < 3) return '';
    var letter = function (l) { return l.replace(/[+−-]$/, ''); };
    var groups = {};
    chips.forEach(function (c) { var g = letter(c.l); (groups[g] = groups[g] || []).push(c.v); });
    var vmax = Math.max.apply(null, chips.map(function (c) { return c.v; }).concat([ex]));
    var max = Math.ceil(vmax * 1.08 / 100) * 100;
    var bands = [], prev = 0;
    Object.keys(groups).map(function (g) { return { g: g, lo: Math.min.apply(null, groups[g]), hi: Math.max.apply(null, groups[g]) }; })
      .sort(function (a, b) { return a.lo - b.lo; })
      .forEach(function (r, i) {
        if (r.lo < prev) return;                                        // overlapping letters: keep the first
        if (r.lo > prev) bands.push({ to: r.lo });
        bands.push({ to: Math.max(r.hi, r.lo + max * 0.01), tone: i ? 'neg' : 'negl', label: esc(r.g) + ' ' + fx(r.lo, 0) + '–' + fx(r.hi, 0) });
        prev = Math.max(r.hi, r.lo + max * 0.01);
      });
    if (prev < max) bands.push({ to: max });
    var tighter = chips.filter(function (c) { return c.v < ex; }).map(function (c) { return esc(c.l); });
    var wider = chips.filter(function (c) { return c.v >= ex; }).map(function (c) { return esc(c.l); });
    var cap = 'Each orange tick is one junk notch’s median spread today (3–7y, unsecured FINRA bonds). The ' + fx(ex, 0) + ' bp example is '
      + (tighter.length ? 'wider than ' + tighter.join(', ') + ' (generous there)' : '') + (tighter.length && wider.length ? ' and ' : '')
      + (wider.length ? 'tighter than ' + wider.join(', ') + ' (thin there)' : '') + '.';
    return fig(cap, IG.meter({
      k: 'Today’s spread for each notch <small>— coloured bands span the notches of one letter</small>',
      min: 0, max: max, value: ex, vlab: 'the ' + fx(ex, 0) + ' bp example', bands: bands,
      marks: chips.map(function (c) { return { v: c.v, label: '' }; }), lo: '0 bp · tighter = safer', hi: max + ' bp', cls: 'igb-ticks',
    }), { cls: 'igb-fig' });
  }
  IG.pass('bonds-guide', '#guide', function (sec) {
    if (!sec.querySelector('details.tcb-sub')) return false;           // wait for tip_cards.js to fold the headings
    var lead = sec.querySelector(':scope > p');
    if (lead && !once(sec, 'igb-ladder')) lead.insertAdjacentHTML('afterend', ladder());
    var d = sub(sec, /^Why the notch matters/i);
    if (d && !once(d, 'igb-rows')) {
      var p = body(d).querySelector('p'), html = worked(d);
      if (p && html) p.insertAdjacentHTML('afterend', html);
    }
  });

  /* ═══ 2 · About ▸ Reading an issuer page ═══
     (a) rates vs spread: duration × a 1-point Treasury move = the price move, and price-vs-spread as a pair;
     (b) DTS as two multiplications that land on the same number, and the price split par − rates − credit. */
  IG.pass('bonds-issuer-guide', '#issuerguide', function (sec) {
    if (!sec.querySelector('details.tcb-sub')) return false;
    var d1 = sub(sec, /^First, the one distinction/i);
    if (d1 && !once(d1, 'igb-stack')) {
      var t1 = txt(body(d1)), m = t1.match(/roughly\s+(\d+)\s+years of duration,\s*so a\s+(\d+)-percentage-point rise[^%]*?about\s+(\d+)%/i);
      var dur = m ? +m[1] : null, dy = m ? +m[2] : null;
      var html = fig('Every corporate yield is two layers. The price mostly moves with the first, so read credit on the <b>spread</b>.',
        flow([{ k: 'Government yield, same maturity', v: 'rates' }, '+', { k: 'This borrower’s extra', v: 'spread', s: 'in bp · 1 bp = 0.01%' }, '=', { k: 'The bond’s yield', v: 'yield' }], { cls: 'igb-stack' })
        + (dur ? flow([{ k: 'Duration', v: '~' + dur + ' years' }, '×', { k: 'Treasury yield rises', v: '+' + dy + ' pt' }, '=', { k: 'Bond price', v: '≈ ' + neg('−' + (dur * dy) + '%'), s: 'whatever the company does' }]) : '')
        + IG.pair({ t: 'Price down, spread flat', b: '<span class="ig-s">a <b>rates</b> story: the market’s view of the company has not changed</span>' },
          { t: 'Spread wider', b: '<span class="ig-s">a <b>credit</b> story: the market charges this borrower more</span>' }, { vs: true }),
        { cls: 'igb-fig' });
      var p1 = body(d1).querySelector('p');
      if (p1) p1.insertAdjacentHTML('afterend', html);
    }
    var d2 = sub(sec, /^Duration, convexity/i), b2 = body(d2);
    /* tip_cards.js turns this block's <dl> into a grid of folded cards a moment later: wait for the grid so the
       pictures land under it, not inside the first card (give up waiting after ~25 mutation rounds) */
    var grid = b2 && b2.querySelector(':scope > .tcb-grid'), dlw = b2 && b2.querySelector(':scope > dl');
    sec._igbTries = (sec._igbTries || 0) + 1;
    if (d2 && !once(d2, 'igb-risk') && (grid || !dlw || sec._igbTries > 25)) {
      var t2 = txt(b2);
      var a = t2.match(/a\s+(\d+)-year bond at\s+(\d+)\s*bp and a\s+(\d+)-year bond at\s+(\d+)\s*bp both carry\s+(\d+)\s*DTS[^%]*?widen\s+(\d+)%/i);
      var r = t2.match(/A price of\s+(\d+)\s+that is\s+[−-](\d+)\s+rates and\s+[−-](\d+)\s+credit/i);
      var parts = '';
      if (a) {
        var w = +a[6] / 100;
        var line = function (yr, bp) {
          return flow([{ k: 'Duration', v: yr + ' years' }, '×', { k: 'Spread', v: bp + ' bp' }, '=', { k: 'DTS', v: String(yr * bp),
            s: 'spreads +' + a[6] + '% → +' + fx(bp * w, 0) + ' bp × ' + yr + ' = ' + neg('−' + fx(yr * bp * w / 100, 1) + '%') }]);
        };
        parts += fig('Credit-spread risk is <b>duration × spread</b> (DTS): spreads move in proportion, so these two bonds lose about the same when spreads widen ' + a[6] + '%.',
          '<div class="igb-dts">' + line(+a[1], +a[2]) + line(+a[3], +a[4]) + '</div>', { cls: 'igb-fig' });
      }
      if (r) {
        var px = +r[1], big = +r[2], small = +r[3], par = px + big + small;
        parts += fig('The verdict line splits a price into par + a rates part + a credit part. Same price, opposite stories:',
          flow([{ k: 'Par', v: String(par) }, '−', { k: 'Rates part', v: String(big) }, '−', { k: 'Credit part', v: String(small) }, '=', { k: 'Price', v: String(px), s: 'a duration story' }], { lead: '<b>A</b>' })
          + flow([{ k: 'Par', v: String(par) }, '−', { k: 'Rates part', v: String(small) }, '−', { k: 'Credit part', v: neg(String(big)) }, '=', { k: 'Price', v: String(px), s: 'distress' }], { lead: '<b>B</b>' }),
          { cls: 'igb-fig' });
      }
      if (parts) {
        parts = '<div class="igb-risk">' + parts + '</div>';
        if (grid) grid.insertAdjacentHTML('afterend', parts);
        else if (dlw) dlw.insertAdjacentHTML('afterend', parts);
        else b2.insertAdjacentHTML('beforeend', parts);
      }
    }
    return !(d2 && !once(d2, 'igb-risk') && sec._igbTries <= 25);  // keep re-checking until the risk pictures are in
  });

  /* ═══ 3 · Sovereign ▸ Overview ▸ "How to read" ═══
     The top row of the matrix read left to right (stock → cost → dynamics → holders → curve) with its wedge as a
     subtraction, then the text's worked r − g example as three sums. The top row follows the table's sort. */
  function headIdx(tbl) {
    var hr = tbl.tHead && tbl.tHead.rows[tbl.tHead.rows.length - 1];
    var names = hr ? [].slice.call(hr.cells).map(function (c) { return txt(c).replace(/[▾↓↑]/g, '').trim(); }) : [];
    return function (lab) {
      for (var i = 0; i < names.length; i++) if (names[i] === lab || names[i].slice(-lab.length) === lab) return i;
      return -1;
    };
  }
  function rowRead(how) {
    var tbl = document.querySelector('#sov-ovtbl table');
    if (!tbl || !tbl.tBodies[0]) return null;
    var tr = [].slice.call(tbl.tBodies[0].rows).filter(function (r) { return !r.classList.contains('sov-tot') && r.cells.length > 10; })[0];
    if (!tr) return null;
    var ix = headIdx(tbl);
    function cell(lab) { var i = ix(lab); return i < 0 || !tr.cells[i] ? null : tr.cells[i]; }
    function v(lab) { return txt(cell(lab)); }
    function red(lab) { var c = cell(lab); return !!(c && c.querySelector('.neg')); }
    function val(lab, h) { return red(lab) ? neg(h) : h; }
    var name = txt(tr.cells[0]).replace(/^[A-Z]{2,3}\s+/, ''), sig = txt(tr);
    var debt = v('Debt %GDP'), eff = v('Eff. rate'), y10 = v('10Y'), wedge = v('Wedge bp'), rg = v('r − g'), gap = v('Fiscal gap'),
      fo = v('Foreign %'), cb = v('CB %'), d10 = v('Δ10Y 1Y');
    if (!debt || !eff) return null;
    var story = flow([
      { k: 'Stock · debt', v: val('Debt %GDP', esc(debt)), s: 'of GDP' }, '→',
      { k: 'Cost · effective rate', v: val('Eff. rate', esc(eff)), s: '10Y today ' + esc(y10 || '—') }, '→',
      { k: 'Dynamics · r − g', v: val('r − g', esc(rg || '—')), s: 'fiscal gap ' + esc(gap || '—') }, '→',
      { k: 'Holders · foreign', v: val('Foreign %', esc(fo || '—')), s: 'central bank ' + esc(cb || '—') }, '→',
      { k: 'Curve · 10Y, 1 year', v: val('Δ10Y 1Y', esc(d10 || '—')) + ' <small>bp</small>' },
    ], { label: 'The top row read left to right' });
    var wedgeN = num(wedge);
    var wl = (num(y10) != null && num(eff) != null) ? flow([{ k: '10Y today', v: esc(y10), s: 'what new debt costs' }, '−', { k: 'Effective rate', v: esc(eff), s: 'what the whole stock costs' }, '=',
      { k: 'Wedge', v: val('Wedge bp', esc(wedge || sg((num(y10) - num(eff)) * 100, 0))) + ' <small>bp</small>', s: wedgeN > 0 ? 'the bill rises as old bonds roll' : 'refinancing lowers the bill' }]) : '';
    return { sig: sig, html: fig('<b>' + esc(name) + '</b>, the top row as sorted now, read as a story. Red = adds to strain.', story + wl, { cls: 'igb-fig' }) };
  }
  function rgExample(p) {
    var t = txt(p);
    var m = t.match(/debt at\s+(\d+)% of GDP, an effective rate of\s+([\d.]+)% and nominal growth of\s+([\d.]+)%/i);
    var d = t.match(/runs a\s+([\d.]+)% primary deficit/i);
    if (!m) return '';
    var D = +m[1], r = +m[2], g = +m[3], rg = r - g, room = -rg / 100 * D / (1 + g / 100), def = d ? +d[1] : null;
    var allow = room >= 0;
    return fig('The text’s worked example, as three sums: does debt / GDP hold at ' + D + '%?',
      flow([{ k: 'Effective rate r', v: fx(r, 1) + '%' }, '−', { k: 'Nominal growth g', v: fx(g, 1) + '%' }, '=', { k: 'r − g', v: (rg > 0 ? neg : pos)(sg(rg, 1)) + ' <small>pts</small>', s: rg > 0 ? 'interest outruns growth' : 'growth outruns interest' }])
      + flow([{ k: '|r − g|', v: fx(Math.abs(rg), 1) + ' <small>pts</small>' }, '×', { k: 'Debt', v: D + '%', s: 'of GDP' }, '÷', { k: '1 + g', v: fx(1 + g / 100, 2) }, '=',
        { k: allow ? 'Deficit it can run' : 'Surplus it needs', v: fx(Math.abs(room), 1) + '%', s: 'of GDP, before interest' }])
      + (def != null && allow ? flow([{ k: 'Deficit it runs', v: fx(def, 1) + '%' }, '−', { k: 'Deficit it can run', v: fx(room, 1) + '%' }, '=',
        { k: 'Fiscal gap', v: neg(fx(def - room, 1)) + ' <small>pts</small>', s: 'debt / GDP rises unless the budget tightens this much' }]) : ''),
      { cls: 'igb-fig' });
  }
  IG.pass('sov-overview-how', '.sov-explain', function (ex) {
    var note = ex.querySelector(':scope > .note'), howb = ex.querySelector('.sov-howb');
    if (!howb || !/^One row per government/.test(txt(note))) return true;
    if (!howb.querySelector(':scope > .igb-row')) {
      var ps = [].slice.call(howb.querySelectorAll(':scope > p'));
      var p1 = ps.filter(function (p) { return /^Read left to right/i.test(txt(p)); })[0], p2 = ps.filter(function (p) { return /^Worked example/i.test(txt(p)); })[0];
      var orig = [p1, p2].filter(Boolean).map(function (p) { return p.outerHTML; }).join('');
      var ex2 = p2 ? rgExample(p2) : '';
      [p1, p2].forEach(function (p) { if (p) p.remove(); });
      howb.insertAdjacentHTML('afterbegin', '<div class="igb-row"></div>' + ex2);
      if (orig) howb.insertAdjacentHTML('beforeend', IG.keepText(orig));
    }
    var host = howb.querySelector(':scope > .igb-row'), rr = rowRead();
    if (rr && host.getAttribute('data-sig') !== rr.sig) { host.innerHTML = rr.html; host.setAttribute('data-sig', rr.sig); }
    return false;                                                      // the fold outlives table re-sorts: re-check
  });

  /* ═══ 4 · Sovereign ▸ Country ▸ r − g ═══
     The card's own sentence as sums: r − g, the balance that holds debt / GDP flat, the gap to the balance it
     runs, and what repricing the stock at today's 10Y would add. The sentence moves behind "Full text". */
  IG.pass('sov-rg', '#sov-c-rg .sov-rgs', function (p) {
    if (p.closest('.ig-text')) return true;                           // the copy kept behind "Full text"
    var b = [].slice.call(p.querySelectorAll('b')).map(function (x) { return txt(x); });
    if (b.length < 6) return true;
    var D = num(b[0]), r = num(b[1]), g = num(b[2]), stab = num(b[3]), pb = num(b[4]), gap = num(b[5]);
    if ([D, r, g, stab, pb, gap].some(function (x) { return x == null; })) return true;
    var rising = /keeps rising/.test(txt(p));
    var gapS = rising ? gap : -gap;                                    // printed as a size; the sentence says which way
    var stab2 = (r - g) / 100 * D / (1 + g / 100);
    var close = Math.abs(stab2 - pb - gapS) < 0.051;
    var nt = p.nextElementSibling && p.nextElementSibling.classList.contains('note') ? p.nextElementSibling : null;
    var per = nt ? num((txt(nt).match(/by about\s+([\d.]+)\s*pts/) || [])[1]) : null;
    var w = nt ? txt(nt).match(/today's 10Y \(([\d.]+)%, wedge ([+−-]?\d+) bp\), that alone would move it by ([+−-]?[\d.]+) pts/) : null;
    var html = flow([{ k: 'Effective rate r', v: esc(b[1]) }, '−', { k: 'Nominal growth g', v: esc(b[2]) }, '=',
      { k: 'r − g', v: (r - g > 0 ? neg : pos)(sg(r - g, 2)) + ' <small>pts</small>', s: r - g > 0 ? 'interest outruns growth' : 'growth does part of the work' }])
      + flow([{ k: 'r − g', v: sg(r - g, 2) + ' <small>pts</small>' }, '÷', { k: '1 + g', v: fx(1 + g / 100, 4) }, '×', { k: 'Last year’s debt', v: esc(b[0]), s: 'of GDP' }, '=',
        { k: 'Balance that holds debt flat', v: sg(stab2, 2) + '%', s: 'of GDP, before interest' }])
      + flow([{ k: 'Balance needed', v: sg(stab2, 2) + '%' }, '−', { k: 'Balance it runs', v: esc(b[4]) }, close ? '=' : '≈',
        { k: 'Fiscal gap', v: (rising ? neg : pos)(esc(b[5])), s: rising ? 'debt / GDP keeps rising' : 'room: debt / GDP holds or falls', cls: 'ig-res' }])
      + (w && per != null ? flow([{ k: 'Wedge: 10Y − r', v: fx(num(w[2]) / 100, 2) + ' <small>pts</small>', s: 'today’s 10Y ' + esc(w[1]) + '%' }, '×', { k: 'Per point of r', v: fx(per, 2) + ' <small>pts</small>', s: 'debt ÷ (1 + g)' }, '=',
        { k: 'If the whole stock repriced', v: (num(w[3]) > 0 ? neg : pos)(esc(w[3])) + ' <small>pts</small>', s: num(w[3]) > 0 ? 'more balance needed' : 'less balance needed' }]) : '');
    var orig = p.outerHTML + (nt ? nt.outerHTML : '');
    p.insertAdjacentHTML('beforebegin', fig('The card’s sentence, as sums: what holds debt / GDP flat, and how far the budget is from it.', html, { cls: 'igb-fig igb-rg' }) + IG.keepText(orig));
    if (nt) nt.remove();
    p.remove();
  });

  /* ═══ 5 · Sovereign ▸ Country ▸ Eurostat detail ▸ "How to read" ═══
     Average maturity on a meter beside the text's UK / "many others" marks, and the short bucket as one product:
     due within a year × (today's 10Y − apparent cost) = how fast market yields reach the average cost. */
  IG.pass('sov-eu', '#sov-c-eu details.sov-how', function (det) {
    if (det.closest('.ig-text') || det.querySelector('.ig-fig')) return true;
    var box = det.closest('#sov-c-eu'), howb = det.querySelector('.sov-howb'), p = howb && howb.querySelector('p');
    if (!p) return true;
    var facts = txt(box.querySelector(':scope > p.note')), name = txt(box.querySelector('h3')).replace(/\s+—.*$/, '');
    var mat = num((facts.match(/average maturity\s+([\d.]+)\s*years/) || [])[1]);
    var st = num((facts.match(/due within a year\s+([\d.]+)%/) || [])[1]);
    var ac = num((facts.match(/apparent cost of debt\s+([\d.]+)%/) || [])[1]);
    var rgn = document.querySelector('#sov-c-rg');
    var y10 = num(((rgn ? rgn.textContent : '').match(/today's 10Y \(([\d.]+)%/) || [])[1]);
    var pt = txt(p), uk = num((pt.match(/UK's ~(\d+)\s*years/) || [])[1]), oth = num((pt.match(/vs ~(\d+) for many others/) || [])[1]);
    if (mat == null && st == null) return true;
    var out = '';
    if (mat != null) {
      var marks = [];
      if (oth != null) marks.push({ v: oth, label: '~' + oth + ' many others' });
      if (uk != null) marks.push({ v: uk, label: 'UK ~' + uk });
      var max = Math.max(16, Math.ceil(Math.max(mat, uk || 0) / 4) * 4 + 2);
      out += IG.meter({ k: 'Average maturity <small>— years until the debt falls due; longer buys time</small>', min: 0, max: max, value: mat, vlab: esc(name) + ' ' + fx(mat, 1) + ' y',
        marks: marks, lo: '0', hi: max + ' years' });
    }
    if (st != null && ac != null && y10 != null) {
      var add = st / 100 * (y10 - ac);
      out += flow([{ k: 'Due within a year', v: fx(st, 1) + '%', s: 'of the debt' }, '×', { k: '10Y today − apparent cost', v: sg(y10 - ac, 2) + ' <small>pts</small>', s: fx(y10, 2) + '% − ' + fx(ac, 2) + '%' }, '=',
        { k: 'Average cost moves', v: (add > 0 ? neg : pos)(sg(add, 2)) + ' <small>pts</small>', s: 'within a year, if it rolled into 10-year paper' }]);
    }
    if (!out) return true;
    var sents = p.innerHTML.split(/(?<=[.)])\s+(?=[A-Z])/);
    howb.insertAdjacentHTML('afterbegin', fig('The short bucket is the fastest road from market yields into the interest bill; a long average maturity slows it.', out, { cls: 'igb-fig' })
      + (sents.length > 1 ? '<div class="ig-sub igb-keep">' + sents.slice(1).join(' ') + '</div>' : '') + IG.keepText(p.outerHTML));
    p.remove();
  });

  /* ═══ 6 · Sovereign ▸ Who owns whom ═══
     The verdict sentence as bars: who holds the issuer's debt, in % with the dollars on the bar. The US line splits
     foreigners / Fed / trust funds / US private holders; other issuers non-residents / central bank / everyone else. */
  IG.pass('sov-owners', '.sov-verdict', function (v) {
    var h = v.querySelector('h1'), t = txt(h);
    if (!/\bowes\b/.test(t) || !/hold/.test(t)) return true;
    var rows = [], cap = '';
    var us = t.match(/^The United States owes \$([\d.]+)\s*tn: foreigners hold \$([\d.]+)\s*tn \((\d+)%\)(?:, the Fed \$([\d.]+)\s*tn \((\d+)%\))?(?:, government trust funds \$([\d.]+)\s*tn \((\d+)%\))?(?:, and US private holders the remaining \$([\d.]+)\s*tn \((\d+)%\))?/);
    if (us) {
      rows.push({ k: 'Foreigners', v: +us[3], lab: us[3] + '% · $' + us[2] + ' tn' });
      if (us[4]) rows.push({ k: 'Federal Reserve', v: +us[5], lab: us[5] + '% · $' + us[4] + ' tn' });
      if (us[6]) rows.push({ k: 'Trust funds', v: +us[7], lab: us[7] + '% · $' + us[6] + ' tn', tag: 'owed to itself' });
      if (us[8]) rows.push({ k: 'US private', v: +us[9], lab: us[9] + '% · $' + us[8] + ' tn' });
      cap = 'Who holds the <b>$' + esc(us[1]) + ' tn</b> the United States owes. Trust funds are debt the government owes itself (Social Security, Medicare).';
    } else {
      var o = t.match(/^(.+?) owes \$([\d.]+)\s*(tn|bn)[^;]*;\s*non-residents hold about (\d+)%(?: \(\$([\d.]+)\s*(tn|bn)\))?(?:, the central bank (\d+)%)?/);
      if (!o) return true;
      var fo = +o[4], cb = o[7] != null ? +o[7] : null, tot = +o[2], u = o[3];
      rows.push({ k: 'Non-residents', v: fo, lab: fo + '%' + (o[5] ? ' · $' + o[5] + ' ' + o[6] : '') });
      if (cb != null) rows.push({ k: 'Central bank', v: cb, lab: cb + '% · ≈$' + fx(tot * cb / 100, 2) + ' ' + u });
      var rest = 100 - fo - (cb || 0);
      if (rest > 0) rows.push({ k: 'Everyone else', v: rest, lab: fx(rest, 0) + '% · ≈$' + fx(tot * rest / 100, 2) + ' ' + u, dash: true, tag: 'the rest' });
      cap = 'Who holds the <b>$' + esc(o[2]) + ' ' + esc(u) + '</b> ' + esc(o[1]) + ' owes. “Everyone else” is what is left: home banks, insurers, funds and households (dashed: not split by the source).';
    }
    if (rows.length < 2) return true;
    rows.forEach(function (r) { r.k = esc(r.k); r.lab = esc(r.lab); r.tag = r.tag ? esc(r.tag) : ''; });
    v.insertAdjacentHTML('afterend', fig(cap, hbars(rows, 100), { cls: 'igb-fig igb-hold' }));
  });

  /* ═══ 4 · Home (the root page) — the KPI tiles as pictures, 2026-11-21 ═══
     Before this the root page drew nothing until the About guide was opened. Every number is read from the tiles
     and the verdict's own method line (thresholds included); a picture whose inputs are missing is left out.
     (a) HY and IG medians on the dashboard's own scales, and HY ÷ IG; (b) rating cuts per raise on the trend scale;
     (c) the distressed share of issuers vs of debt; (d) the Treasury curve's slope and today's move. */
  function homeTiles(kp) {
    var m = {};
    [].slice.call(kp.querySelectorAll(':scope > .kpi')).forEach(function (k) {
      m[txt(k.querySelector('.k'))] = { v: txt(k.querySelector('.v')), d: txt(k.querySelector('.d')), t: k.getAttribute('title') || '' };
    });
    return m;
  }
  function ratioWord(x) { return x >= 9.95 ? fx(x, 0) : fx(x, x >= 2 ? 1 : 2); }
  IG.pass('bonds-home', '#main > .kpis', function (kp) {
    var vd = kp.previousElementSibling;
    if (!vd || !vd.matches('section.verdict') || (kp.nextElementSibling && kp.nextElementSibling.classList.contains('igb-home'))) return true;
    var T = homeTiles(kp), method = txt(vd.querySelector('.method')), parts = [];
    var V = function (l) { return T[l] ? num(T[l].v) : null; };
    var D = function (l) { return T[l] ? num(T[l].d) : null; };

    /* (a) spreads on their own scales */
    var hy = V('HY median g-spread'), ig = V('IG median g-spread');
    var th = method.match(/HY median\s*<\s*(\d+)\s*tight,\s*<\s*(\d+)\s*normal,\s*<\s*(\d+)\s*wide/i);
    var it = T['IG median g-spread'] && T['IG median g-spread'].t.match(/under\s+(\d+)\s*bp is a calm[^;]*;\s*(\d+)[–-](\d+)\s*bp is ordinary;\s*over\s+(\d+)\s*bp/i);
    if (hy != null && th) {
      var t1 = +th[1], t2 = +th[2], t3 = +th[3], hmax = Math.ceil(Math.max(t3 * 1.3, hy * 1.15) / 100) * 100;
      var hst = hy < t1 ? 'tight' : hy < t2 ? 'normal' : hy < t3 ? 'wide' : 'stressed';
      var hwhy = { tight: 'risk appetite is strong, and credit is dear to buy', normal: 'an ordinary credit market', wide: 'lenders are charging junk borrowers extra', stressed: 'the market is pricing real default risk' }[hst];
      var body = IG.meter({ k: 'Junk (HY) median spread <small>— bands from the verdict’s thresholds</small>', min: 0, max: hmax, value: hy, vlab: fx(hy, 0) + ' bp',
        bands: [{ to: t1, label: 'tight &lt;' + t1, tone: 'posl' }, { to: t2, label: 'normal' }, { to: t3, label: 'wide', tone: 'negl' }, { to: hmax, label: 'stressed', tone: 'neg' }],
        lo: '0 bp', hi: fx(hmax, 0) + ' bp', cls: 'igb-sprd' });
      var igw = '';
      if (ig != null && it) {
        var c = +it[1], o1 = +it[2], o2 = +it[3], r = +it[4], imax = Math.max(r * 1.25, ig * 1.15);
        igw = ig < c ? 'calm (dear to buy)' : ig < o1 ? 'between calm and ordinary' : ig <= o2 ? 'ordinary' : ig <= r ? 'wider than ordinary' : 'being repriced';
        body += IG.meter({ k: 'Investment-grade (IG) median spread <small>— bands from the tile’s own guide</small>', min: 0, max: imax, value: ig, vlab: fx(ig, 0) + ' bp',
          bands: [{ to: c, label: 'calm &lt;' + c, tone: 'posl' }, { to: o1 }, { to: o2, label: 'ordinary' }, { to: r }, { to: imax, label: 'repriced', tone: 'neg' }],
          lo: '0 bp', hi: fx(imax, 0) + ' bp', cls: 'igb-sprd' });
      }
      var rat = ig ? hy / ig : null;
      if (rat) body += flow([{ k: 'HY median', v: fx(hy, 0) + ' bp' }, '÷', { k: 'IG median', v: fx(ig, 0) + ' bp' }, '=', { k: 'Junk pays', v: ratioWord(rat) + '×', s: 'what IG pays over Treasuries' }]);
      parts.push(fig('Spread = the extra yield over a Treasury of the same maturity (1 bp = 0.01%). Junk at <b>' + fx(hy, 0) + ' bp</b> is <b>' + hst + '</b>: ' + hwhy + '.'
        + (igw ? ' Investment grade at <b>' + fx(ig, 0) + ' bp</b> is ' + igw + '.' : '')
        + (rat ? ' Watch the ratio as well as the level: junk widening while IG holds means trouble confined to weak balance sheets; both widening together is systemic.' : ''), body, { cls: 'igb-fig' }));
    }

    /* (b) rating cuts per raise */
    var dn = V('Downgrades 30d'), up = V('Upgrades 30d');
    var tr = method.match(/>\s*([\d.]+)\s*deteriorating,\s*<\s*([\d.]+)\s*improving/i);
    if (dn != null && up != null) {
      var bmax = Math.max(dn, up, 1), b = IG.bars([{ k: 'Downgrades', v: dn, lab: String(dn), tone: 'neg' }, { k: 'Upgrades', v: up, lab: String(up), tone: 'pos' }], { max: bmax });
      var cap = esc(String(dn)) + ' rating cuts against ' + esc(String(up)) + ' raises in the last 30 days (S&amp;P, Moody’s and Fitch, one count per issuer).';
      if (up > 0) {
        var q = dn / up;
        b += flow([{ k: 'Downgrades', v: String(dn) }, '÷', { k: 'Upgrades', v: String(up) }, '=', { k: 'Cuts per raise', v: fx(q, 2) }]);
        if (tr) {
          var hi = +tr[1], lo = +tr[2], qmax = Math.max(hi * 1.7, q * 1.15);
          var qst = q > hi ? 'deteriorating' : q < lo ? 'improving' : 'balanced';
          b += IG.meter({ k: 'Cuts per raise on the trend scale', min: 0, max: qmax, value: q, vlab: fx(q, 2),
            bands: [{ to: lo, label: 'improving', tone: 'posl' }, { to: hi, label: 'balanced' }, { to: qmax, label: 'deteriorating', tone: 'negl' }],
            lo: '0', hi: fx(qmax, 1), cls: 'igb-sprd' });
          cap += ' That is <b>' + fx(q, 2) + ' cuts per raise</b>, in the <b>' + qst + '</b> band (' + lo + ' to ' + hi + '). Agencies cut faster than they raise, so a little above 1 is normal; a sharp turn past ' + hi + ' marks a credit cycle rolling over.';
        }
      }
      parts.push(fig(cap, b, { cls: 'igb-fig' }));
    }

    /* (c) distressed: share of issuers vs share of the debt */
    var nd = V('Distressed issuers'), nu = V('Universe');
    var fd = T['Distressed issuers'] && T['Distressed issuers'].d.match(/\$([\d,.]+)\s*B/), fu = T['Universe'] && T['Universe'].d.match(/\$([\d,.]+)\s*B/);
    if (nd != null && nu && fd && fu) {
      var sd = nd / nu * 100, fdv = num(fd[1]), fuv = num(fu[1]), sf = fuv ? fdv / fuv * 100 : null;
      if (sf != null) {
        var who = sd > sf * 1.5 ? 'The trouble sits mostly with <b>smaller borrowers</b>: their share of issuers is bigger than their share of the debt.'
          : sf > sd * 1.5 ? 'The trouble has reached <b>larger balance sheets</b>: its share of the debt is bigger than its share of issuers.'
          : 'Count and debt are in step: distress is spread about evenly by size.';
        var per = function (x) { return x >= 0.95 ? fx(x, 0) : fx(x, 1); };
        parts.push(fig('Distressed = at least one bond 1,000 bp or more over Treasuries, or yielding 10% or more. About <b>' + per(sd) + ' in every 100 issuers</b> qualify, but only about <b>$' + per(sf) + ' in every $100</b> of debt ('
          + esc('$' + fd[1] + 'B') + ' of $' + fuv.toFixed(1).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + 'B). ' + who,
          IG.split([{ k: 'Issuers <small>' + esc(T['Distressed issuers'].v) + ' of ' + fx(nu, 0).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '</small>', segs: [{ w: sd, tone: 'neg' }, { w: 100 - sd, tone: 'mid' }], s: fx(sd, 1) + '%' },
            { k: 'Debt, face value', segs: [{ w: sf, tone: 'neg' }, { w: 100 - sf, tone: 'mid' }], s: fx(sf, 1) + '%' }],
            { key: [{ tone: 'neg', label: 'distressed' }, { tone: 'mid', label: 'the rest' }] }), { cls: 'igb-fig' }));
      }
    }

    /* (d) the Treasury curve: slope, and today's move */
    var y2 = V('US 2Y'), y10 = V('US 10Y'), y30 = V('US 30Y'), d2 = D('US 2Y'), d10 = D('US 10Y'), d30 = D('US 30Y');
    if (y2 != null && y30 != null) {
      var sl = (y30 - y2) * 100, cb = flow([{ k: '30-year', v: fx(y30, 2) + '%' }, '−', { k: '2-year', v: fx(y2, 2) + '%' }, '=',
        { k: 'Curve slope', v: sg(sl, 0, ' bp'), s: sl >= 0 ? 'long money costs more' : 'inverted: short money costs more' }]);
      var ccap = 'Every corporate yield sits on this curve. The 30-year pays <b>' + sg(sl, 0, ' bp') + '</b> over the 2-year' + (sl >= 0 ? ', the normal upward slope.' : ': an inverted curve, which has often come before a recession.');
      if (d2 != null && d30 != null) {
        var rows = [['2-year', d2], ['10-year', d10], ['30-year', d30]].filter(function (x) { return x[1] != null; })
          .map(function (x) { return { k: x[0], v: x[1], lab: sg(x[1], 1, ' bp'), tone: 'nil' }; });
        cb += IG.dbars(rows, { axis: ['◀ yield fell, price up', 'yield rose, price down ▶'] });
        var st = d30 - d2;
        ccap += ' Today the 2-year moved ' + sg(d2, 1, ' bp') + ' and the 30-year ' + sg(d30, 1, ' bp') + ', so the gap ' + (Math.abs(st) < 0.5 ? 'barely changed.' : (st > 0 ? 'widened' : 'narrowed') + ' by ' + fx(Math.abs(st), 1) + ' bp: a slightly <b>' + (st > 0 ? 'steeper' : 'flatter') + '</b> curve.');
      }
      parts.push(fig(ccap, cb, { cls: 'igb-fig' }));
    }

    if (!parts.length) return true;
    kp.insertAdjacentHTML('afterend', '<div class="igb-home">' + IG.fold('◧ These numbers as pictures — where spreads sit, rating moves, distress by size, the curve', parts.join(''), 'igb-home') + '</div>');
  });
})();
