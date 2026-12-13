"""Generate fresh synthetic wrapped/direct/multipage/QR PDF fixtures and run both modes."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
from PIL import Image
import qrcode
from reportlab.pdfgen import canvas
from reportlab import rl_config

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",required=True)
    p.add_argument("--samples",default="samples/synthetic")
    a=p.parse_args()
    root=Path(a.output).resolve()
    samples=Path(a.samples).resolve()
    if root==samples or samples in root.parents or root in samples.parents:
        raise ValueError("separate output required")
    images=sorted(samples.rglob("*.jpg"))
    if not images:
        raise ValueError("no synthetic JPEG fixtures")
    root.mkdir(exist_ok=False)
    qr=qrcode.make("DOCFIX-SYNTHETIC-QR").convert("RGB")
    qr_path=root/"synthetic-qr.jpg"
    qr.save(qr_path,quality=98)
    for name,wrapped in (("wrapped",1),("direct",0)):
        folder=root/name
        folder.mkdir()
        rl_config.useA85=wrapped
        for i,src in enumerate([*images,qr_path]):
            with Image.open(src) as im:
                w,h=im.size
            scale=min(595/w,842/h)
            c=canvas.Canvas(str(folder/f"sample_{i}.pdf"),pagesize=(595,842))
            c.drawImage(str(src),(595-w*scale)/2,(842-h*scale)/2,w*scale,h*scale)
            c.showPage()
            if src==qr_path:
                c.drawString(30,700,"Synthetic second page")
                c.showPage()
            c.save()
        for mode in ("lossless","lossy"):
            cmd=[sys.executable,str(Path(__file__).with_name("batch.py")),
                 "--local",str(folder),"--output",str(root/f"{name}-{mode}"),
                 "--min-bytes","1","--limit","100"]
            if mode=="lossy":
                cmd.append("--allow-lossy")
            print(name,mode,flush=True)
            subprocess.run(cmd,check=True)

if __name__=="__main__":
    main()
