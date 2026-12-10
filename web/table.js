// Query results for people to read. Up to 7 columns: a table (short values on one line, long text wrapped at a
// readable width). Wider results: one card per row, each value under its column name, so nothing needs
// scrolling sideways. `cell` turns a value into escaped HTML.
export function resultTable(rows, cols, cell) {
  const td = (v) => `<td${String(v).length > 32 ? ' class="long"' : ""}>${v}</td>`;
  if (cols.length <= 7) {
    return `<table><tr>${cols.map((c) => `<th>${cell(c)}</th>`).join("")}</tr>` +
      rows.map((r) => `<tr>${cols.map((c) => td(cell(r[c]))).join("")}</tr>`).join("") + "</table>";
  }
  return `<div class="records">` + rows.map((r) => `<dl class="record">` +
    cols.map((c) => `<div${String(cell(r[c])).length > 32 ? ' class="long"' : ""}><dt>${cell(c)}</dt><dd>${cell(r[c]) || "–"}</dd></div>`).join("") +
    `</dl>`).join("") + `</div>`;
}
