# Bracket autodesign

Give it a load, a material and limits. It draws a wall bracket in CAD, runs the stress analysis, and keeps changing the dimensions until the bracket is as light as it can find while still strong and stiff enough. Everything it uses is free and open source.

![Replay of a run: design on the left, stress on the right](docs/replay.gif)

## Result of the example

2500 N at 120 mm reach, aluminium 6061-T6, safety factor 2 on yield, at most 0.5 mm deflection.

| | First guess | Final |
|---|---|---|
| Mass | 352 g | **270 g (23% lighter)** |
| Peak von Mises stress (limit 138 MPa) | 109 MPa | 117 MPa |
| Deflection at the free end (limit 0.50 mm) | 0.390 mm | 0.497 mm |

![Stress on the middle section](examples/results/stress.png)

Full output: [report](examples/results/report.md), [accuracy checks](examples/results/verification.md), [STEP file](examples/results/bracket.step). To replay the run, download `examples/results/dashboard.html` and open it in a browser.

## How it works

1. **CAD:** [CadQuery](https://github.com/CadQuery/cadquery) builds the bracket from three dimensions: shelf thickness, rib thickness and rib depth.
2. **Mesh:** [Gmsh](https://gmsh.info) fills it with 10-node tetrahedra, smaller where the arm meets the wall plate. The bracket is symmetric, so only half is solved.
3. **Solve:** [CalculiX](http://www.calculix.de) computes stress and deflection.
4. **Search:** SciPy's COBYLA method picks the next dimensions to try. It needs no gradients, which suits results that carry a little noise from remeshing.
5. **Sizing:** the best design is moved to 0.5 mm steps and trimmed one step at a time on a finer mesh.

## Is it accurate?

- A plain cantilever matches beam theory to within 0.01% for deflection and mid-span stress.
- Peak stress and deflection of the final bracket each change by less than 1% between the coarsest and finest of four meshes.

Run with `--verify` to repeat both checks.

## Run it

With [Miniforge](https://github.com/conda-forge/miniforge) or Anaconda, from this folder:

```
conda env create -f environment.yml
conda activate bracket
python -m autobracket run examples/bracket.toml --live
```

`--live` opens the dashboard and follows the run as it happens. Files go to `results/`. The example takes a few minutes.

On Ubuntu without conda: `sudo apt install calculix-ccx libglu1-mesa libxft2 libxcursor1 libxinerama1`, then `pip install -r requirements.txt`.

To design your own bracket, copy `examples/bracket.toml` and change the numbers. Tests: `python -m pytest`.

## Limits

This is a linear static analysis with the wall face held rigid. It does not check bolts, wall flexibility, fatigue, buckling or impact. The search finds a good local answer, not a proven global best. In the example the rib depth ends at the edge of its allowed range, so a deeper rib could be lighter still. Have a qualified engineer check any part that carries a real load.

## Licence

MIT
