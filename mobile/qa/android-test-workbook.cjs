// Feed the same synthetic import rows to the XLSX decoder. No disk output.
const { createRequire } = require("node:module");
const { resolve } = require("node:path");
const worker = createRequire(resolve(__dirname, "../../apps/worker/package.json"));
const Excel = worker("exceljs");
const input = require("node:fs").readFileSync(0, "utf8").trim().split("\n");
if (input.length !== 4 || input[0] !== "Prenume,Nume,Grup,ContactCSV") process.exit(2);
const book = new Excel.Workbook();
const sheet = book.addWorksheet("Participanți");
for (const row of input) sheet.addRow(row.split(","));
book.xlsx.writeBuffer().then(buffer => process.stdout.write(buffer)).catch(() => process.exit(2));
