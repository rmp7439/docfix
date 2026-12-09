# DocFix — Feasibility Experiments

## Experiments

| Experiment | Configurations | Purpose |
|---|---:|---|
| 01 | 60 | Basic image compression |
| 02 | 48 | Simulated camera photographs |
| 03 | 48 | Direct JPEG-to-PDF embedding |
| 04 | 16 | Real document compression |
| 05 | 16 | Real selfie compression |

Total configurations evaluated: 188.

## Initial Processing Defaults

### Selfies

- Maximum resolution: 1024 x 1024
- JPEG quality: 90
- Centered square crop
- No upscaling

### Document Photographs

- Maximum dimension: 2000 pixels
- JPEG quality: 90
- Preserve aspect ratio
- Direct JPEG embedding into A4 PDF
- No upscaling

## Findings

- Direct JPEG embedding avoids unnecessary PDF overhead.
- Compression effectiveness varies with source characteristics.
- Recompression can sometimes increase file size.
- Document quality takes priority over storage reduction.
- Initial visual verification passed on selected samples.

## Limitations

- Limited real-world sample size.
- Experimental baselines approximate production processing.
- Cloud performance and peak memory remain unverified.
- Existing PDF optimization has not yet been evaluated.
- Results do not establish production-wide quality guarantees.

Private photographs and generated outputs must not be
committed to the repository.