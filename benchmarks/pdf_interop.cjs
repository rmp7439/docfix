// Match onboarding-backend's pdf-lib 1.17.1 merge and JPEG embedding APIs.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { PDFDocument } = require("pdf-lib");
const root = process.argv[2];
const read = name => fs.readFileSync(path.join(root, name));

async function main() {
  const merged = await PDFDocument.create();
  for (const [name, count] of [
    ["document-jpeg.pdf", 1], ["document-png.pdf", 1], ["existing.pdf", 2],
  ]) {
    const source = await PDFDocument.load(read(name));
    assert.equal(source.getPageCount(), count);
    if (name !== "existing.pdf") {
      const {width, height} = source.getPage(0).getSize();
      assert.ok(Math.abs(width - 595.28) < 0.1);
      assert.ok(Math.abs(height - 841.89) < 0.1);
    }
    const pages = await merged.copyPages(source, source.getPageIndices());
    pages.forEach(page => merged.addPage(page));
  }
  for (const name of ["selfie-jpeg.jpg", "selfie-png.jpg"]) {
    const image = await merged.embedJpg(read(name));
    assert.equal(image.width, 1024);
    assert.equal(image.height, 1024);
    const page = merged.addPage([595.28, 841.89]);
    page.drawImage(image, {x: 0, y: 0, width: 100, height: 100});
  }
  const reopened = await PDFDocument.load(await merged.save());
  assert.equal(reopened.getPageCount(), 6);
  console.log("pdf-lib 1.17.1: A4, multi-page merge and selfie embedding passed");
}
main().catch(error => { console.error(error); process.exitCode = 1; });
