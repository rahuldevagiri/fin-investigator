// Minimal Markdown -> Word (.docx) converter for the three submission documents.
// Supports: # / ## / ### headings, paragraphs, - and 1. lists, | tables |, ``` code blocks,
// > quotes, ![caption](image.png), **bold**, *italic* and `code`. Images are read relative to the
// Markdown file. --small makes the text slightly smaller (not used for the submitted files).
//
// Setup (once):  npm install            (installs the "docx" package pinned in package.json)
// Usage:         node scripts/md2docx.js docs/report/report.md docs/submission/Technical_Report.docx
//                node scripts/md2docx.js docs/report/evaluation_results.md docs/submission/Evaluation_Results.docx
//                node scripts/md2docx.js docs/report/ai_usage.md docs/submission/AI_Usage_Documentation.docx
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, LevelFormat, ImageRun, Footer, PageNumber, BorderStyle, HeadingLevel,
} = require("docx");

const [, , inFile, outFile, flag] = process.argv;
const compact = flag === "--small";          // AI usage doc: tighter spacing to fit 2 pages
const md = fs.readFileSync(inFile, "utf8").replace(/\r\n/g, "\n");
const baseDir = path.dirname(path.resolve(inFile));

const FONT = "Calibri";
const BODY = compact ? 20 : 22;              // half-points: 10 / 11 pt
const TABLE = compact ? 16 : 17;             // 8 / 8.5 pt
const PAGE_W = 11906, MARGIN = compact ? 1080 : 1134;   // A4; 0.75 in / 2 cm
const CONTENT_W = PAGE_W - 2 * MARGIN;
const AFTER = compact ? 60 : 100;

// ---------- inline formatting: **bold**, *italic*, `code`
function runs(text, opts = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;
  let last = 0, m;
  const size = opts.size || BODY;
  const push = (t, extra = {}) => { if (t) out.push(new TextRun({ text: t, font: FONT, size, ...opts.run, ...extra })); };
  while ((m = re.exec(text))) {
    push(text.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith("**")) push(tok.slice(2, -2), { bold: true });
    else if (tok.startsWith("`")) out.push(new TextRun({ text: tok.slice(1, -1), font: "Consolas", size: size - 2, ...opts.run }));
    else push(tok.slice(1, -1), { italics: true });
    last = m.index + tok.length;
  }
  push(text.slice(last));
  return out;
}

// ---------- tables
function splitRow(line) {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").replace(/\\\|/g, "\u0000")
    .split("|").map(c => c.trim().replace(/\u0000/g, "|"));
}
function makeTable(lines) {
  const body = lines.map(splitRow).filter(r => !r.every(c => /^:?-+:?$/.test(c)));
  const n = Math.max(...body.map(r => r.length));
  const weight = Array.from({ length: n }, (_, j) =>
    Math.min(45, Math.max(6, ...body.map(r => (r[j] || "").replace(/[*`]/g, "").length))));
  const total = weight.reduce((a, b) => a + b, 0);
  const widths = weight.map(w => Math.floor(CONTENT_W * w / total));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
  const borders = { top: border, bottom: border, left: border, right: border };
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    rows: body.map((r, i) => new TableRow({
      tableHeader: i === 0,
      cantSplit: true,
      children: Array.from({ length: n }, (_, j) => new TableCell({
        width: { size: widths[j], type: WidthType.DXA },
        borders,
        margins: { top: 40, bottom: 40, left: 80, right: 80 },
        shading: i === 0 ? { type: ShadingType.CLEAR, color: "auto", fill: "D9E2F3" } : undefined,
        children: [new Paragraph({ spacing: { after: 0 }, children: runs(r[j] || "", { size: TABLE, run: i === 0 ? { bold: true } : {} }) })],
      })),
    })),
  });
}

// ---------- images (PNG size from the IHDR header)
function image(src, caption) {
  const file = path.resolve(baseDir, src);
  const buf = fs.readFileSync(file);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const maxW = 560;
  const scale = Math.min(1, maxW / w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: Math.round(w * scale), height: Math.round(h * scale) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 },
      children: runs(caption, { size: BODY - 2, run: { italics: true, color: "404040" } }) }),
  ];
}

// ---------- block parser
const lines = md.split("\n");
const children = [];
let para = [];
let listInstance = 0;
const flushPara = () => {
  if (para.length) children.push(new Paragraph({ spacing: { after: AFTER + 40, line: compact ? 252 : 264 }, children: runs(para.join(" ")) }));
  para = [];
};
let i = 0;
while (i < lines.length) {
  const line = lines[i];
  if (/^\s*$/.test(line)) { flushPara(); i++; continue; }
  if (/^---+\s*$/.test(line)) { flushPara(); i++; continue; }
  let m;
  if ((m = line.match(/^(#{1,3})\s+(.*)$/))) {
    flushPara();
    const level = m[1].length;
    const style = level === 1 ? "Title" : level === 2 ? "Heading1" : "Heading2";
    children.push(new Paragraph({ style, heading: level === 1 ? HeadingLevel.TITLE : level === 2 ? HeadingLevel.HEADING_1 : HeadingLevel.HEADING_2,
      children: [new TextRun({ text: m[2].replace(/\*\*/g, "") })] }));
    i++; continue;
  }
  if (line.startsWith("```")) {
    flushPara();
    i++;
    const code = [];
    while (i < lines.length && !lines[i].startsWith("```")) code.push(lines[i++]);
    i++;
    code.forEach((c, k) => children.push(new Paragraph({
      spacing: { after: 0, line: 240 }, keepNext: k < code.length - 1,
      shading: { type: ShadingType.CLEAR, color: "auto", fill: "F2F2F2" },
      children: [new TextRun({ text: c || " ", font: "Consolas", size: 15 })],
    })));
    children.push(new Paragraph({ spacing: { after: AFTER }, children: [] }));
    continue;
  }
  if ((m = line.match(/^!\[(.*)\]\((.*)\)\s*$/))) { flushPara(); children.push(...image(m[2], m[1])); i++; continue; }
  if (line.trim().startsWith("|")) {
    flushPara();
    const t = [];
    while (i < lines.length && lines[i].trim().startsWith("|")) t.push(lines[i++]);
    children.push(makeTable(t));
    children.push(new Paragraph({ spacing: { after: 0, line: 160 }, children: [new TextRun({ text: "", size: 8 })] }));
    continue;
  }
  if (line.startsWith(">")) {
    flushPara();
    const q = [];
    while (i < lines.length && lines[i].startsWith(">")) q.push(lines[i++].replace(/^>\s?/, ""));
    children.push(new Paragraph({ indent: { left: 360 }, spacing: { after: AFTER + 40 },
      border: { left: { style: BorderStyle.SINGLE, size: 12, color: "8EAADB", space: 8 } },
      children: runs(q.join(" "), { run: { italics: true, color: "404040" } }) }));
    continue;
  }
  if ((m = line.match(/^(\s*)([-*]|\d+\.)\s+(.*)$/))) {
    flushPara();
    const numbered = /\d/.test(line.trim()[0]);
    listInstance++;
    const inst = listInstance;
    while (i < lines.length && (m = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/))) {
      const level = m[1].length >= 2 ? 1 : 0;
      const isNum = /\d/.test(m[2][0]);
      let text = m[3];
      i++;
      while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*([-*]|\d+\.)\s+/.test(lines[i])) text += " " + lines[i++].trim();
      children.push(new Paragraph({
        numbering: isNum ? { reference: "num", level, instance: inst } : { reference: "bullet", level },
        spacing: { after: compact ? 20 : 40, line: compact ? 252 : 264 },
        children: runs(text),
      }));
    }
    continue;
  }
  para.push(line.trim());
  i++;
}
flushPara();

const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: BODY } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal",
        run: { font: FONT, size: compact ? 32 : 36, bold: true, color: "1F3864" },
        paragraph: { spacing: { before: 0, after: compact ? 60 : 120 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: compact ? 24 : 28, bold: true, color: "1F3864" },
        paragraph: { spacing: { before: compact ? 140 : 280, after: compact ? 60 : 120 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: compact ? 22 : 24, bold: true, color: "2F5496" },
        paragraph: { spacing: { before: compact ? 100 : 200, after: compact ? 40 : 80 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullet", levels: [
        { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } } } },
        { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 240 } } } } ] },
      { reference: "num", levels: [
        { level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 300 } } } },
        { level: 1, format: LevelFormat.LOWER_LETTER, text: "%2)", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 300 } } } } ] },
    ],
  },
  sections: [{
    properties: { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], font: FONT, size: 16, color: "808080" })] })] }) },
    children,
  }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(outFile, b); console.log("wrote", outFile, children.length, "blocks"); });
