# Component outputs and connections

The screenshots in the [README](../README.md) show one working configuration. Open the [V03 canvas](../grasshopper/PMI_Design_Intelligence_V03.gh) to inspect the wires. Every component also has the standard Python **out** port for console messages. Connect it to a Panel for diagnostics.

## Design Impact Engine

Connect the toolkit directory Panel to **Toolkit**, a slider in millimetres to both **ColumnXmm** and **ColumnYmm**, and a Panel containing `{}` to **Parameters**. Separate sliders allow rectangular columns.

| Output | Meaning | Destination |
| --- | --- | --- |
| Direct | Breps of directly changed members | Custom Preview with a red material |
| Indirect | Breps of indirectly affected members | Separate Custom Preview with amber material |
| Unchanged | Breps of unchanged members | Separate Custom Preview with green material |
| ContactMarkers | Points on unchanged members with changed contacts | Point preview |
| Payload | JSON comparing the reference and slider design | Stream Filter input 0 or Heatmap Payload |
| Summary | Gross and net volumes and classification by member ID | Panel |

## Construction Impact Heatmap

Wire **Geometry / Materials** to **G / M** on one Custom Preview. Use a separate preview for each overlay pair: **ContactMarks / ContactMaterial**, **GhostGeometry / GhostMaterial**, and **HighlightGeometry / HighlightMaterial**. Connect **LabelPoints / LabelText** to **L / T** on Text Tag 3D. Connect **Legend** to a Panel. **Colors** and **ElementIDs** follow the same element order as **Geometry**.

### Inputs

| Exact name | Type hint | Default if unwired |
|---|---|---|
| `Toolkit` | Text / str | Required, absolute toolkit path |
| `Payload` | Text / str | Required, GH2 JSON |
| `Mode` | Integer / int | 0 |
| `ShowLabels` | Boolean / bool | True |
| `ShowLegend` | Boolean / bool | True |
| `ShowContacts` | Boolean / bool | True |
| `Transparency` | Float / float | 0.15, where 0 is opaque and 1 is transparent |
| `Filter` | Text / str | All IDs. Enter comma-separated PMI IDs to restrict the preview. |
| `Highlight` | Text / str | Empty. Enter comma-separated PMI IDs to add outlines. |
| `ShowBaseline` | Boolean / bool | False. Shows prior authored bounds for modified members. |
| `Palette` | Text / str | Default palette. Optional JSON, e.g. `{"direct":[198,45,38],"positive":[192,44,55],"negative":[32,97,170]}`. |


### Outputs

| Exact name | Returned value |
|---|---|
| `Geometry` | List of Rhino Breps, authored revision boxes or prior boxes for removed IDs |
| `Colors` | List of System.Drawing.Color values |
| `Materials` | List of Grasshopper GH_Material shaders |
| `ElementIDs` | List of persistent PMI ID strings |
| `LabelPoints` | List of Rhino Point3d values |
| `LabelText` | List of label strings |
| `Legend` | Multiline string |
| `ContactMarks` | List of Rhino ring curves |
| `ContactMaterial` | One GH_Material shader |
| `GhostGeometry` | List of Rhino Breps |
| `GhostMaterial` | One GH_Material shader |
| `HighlightGeometry` | List of Rhino outline curves |
| `HighlightMaterial` | One GH_Material shader |


## Multi-Objective Design Optimizer

Use Panels for JSON configuration, a Boolean Toggle for **Run** and a Value List or Panel for **SelectedScenario**. Wire **SelectedPayload** to Stream Filter input 1 or directly to Heatmap **Payload**. Send the tables, selected parameters, axes and summary to Panels. Preview selected geometry as Breps. Use separate Point previews for the Pareto, dominated and selected points, and wire **PlotPoints / PlotLabels** to Text Tag 3D. The first two objectives define the plot axes.

### Inputs

| Exact name | Type hint | Default or format |
|---|---|---|
| `Toolkit` | Text / str | Absolute toolkit folder |
| `ReferenceParameters` | Text / str | JSON object. Empty uses GH2 V1. SI dimensions in metres. |
| `SearchSpace` | Text / str | JSON object. Unlisted dimensions use the reference. |
| `Objectives` | Text / str | Ordered JSON object of metric to `min` or `max`. Defaults to net volume and authored surface, both minimized. |
| `Constraints` | Text / str | JSON map from metric or numeric parameter to inclusive `min` and/or `max`. |
| `MaxScenarios` | Integer / int | 128 by default. Supported range 1–1,000. |
| `Run` | Boolean / bool | False. A rising edge starts a new evaluation. |
| `SelectedScenario` | Text / str | Feasible-table index or full ID. Empty selects index 0. |
| `Weights` | Text / str | Optional JSON object of objective names to nonnegative weights. |


### Outputs

| Exact name | Value |
|---|---|
| `ScenarioIDs`, `ScenarioTable` | Feasible IDs in selection order, and all scenario rows including infeasible reasons |
| `ParetoIDs`, `ParetoTable` | IDs and rows of all non-dominated alternatives, including ties |
| `SelectedParameters`, `SelectedPayload` | JSON strings. Payload uses GH2’s original comparison schema. |
| `SelectedGeometry` | List of authored Rhino Breps in document units |
| `PlotPoints`, `PlotLabels` | Paired Rhino points and objective labels indexed by ScenarioIDs |
| `ParetoPoints`, `DominatedPoints`, `SelectedPoint` | Separate Rhino point lists for preview |
| `PlotAxes`, `Summary` | Axis description and run diagnostics |

