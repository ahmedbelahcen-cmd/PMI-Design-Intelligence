# PMI Design Intelligence

Explore how a column change propagates through a frame, compare design alternatives and inspect the result in Rhino 8. The repository also includes a separate IFC revision viewer.

## Install the three Grasshopper components

Download and extract the repository. In Grasshopper, open **File → Special Folders → User Object Folder**, copy the three files linked below into that folder and restart Rhino. The components appear under **PMI → Design Intelligence**. Connect one Panel with the full path to the extracted **toolkit/** folder to the **Toolkit** input on each component.

| Component | Installable object | Editable script |
| --- | --- | --- |
| Design Impact Engine | [Engine .ghuser](components/PMI-Design-Impact-Engine.ghuser) | [Python](components/gh_design_impact.py) |
| Construction Impact Heatmap | [Heatmap .ghuser](components/PMI-Construction-Impact-Heatmap.ghuser) | [Python](components/gh_construction_heatmap.py) |
| Multi-Objective Design Optimizer | [Optimizer .ghuser](components/PMI-Multi-Objective-Design-Optimizer.ghuser) | [Python](components/gh_design_optimizer.py) |

### Connect the components

```mermaid
flowchart TD
  A["Column sliders"] --> E["Design Impact Engine"]
  S["Search space and objectives"] --> O["Multi-Objective Design Optimizer"]
  E -->|Payload to input 0| F["Stream Filter"]
  O -->|SelectedPayload to input 1| F
  F -->|Selected JSON to Payload| H["Construction Impact Heatmap"]
  H -->|Geometry and Materials| P["Custom Preview"]
  H -->|LabelPoints and LabelText| T["Text Tag 3D"]
  H -->|Legend| L["Panel"]
```

Set the Stream Filter gate to **0** to see the slider design or **1** to inspect the optimizer selection. For a single source, connect its payload directly to the Heatmap. The [port and wiring guide](docs/component-wiring.md) lists every output, its type and where to connect it.

## Open the team's Grasshopper definition

Open [PMI_Design_Intelligence_V03.gh](grasshopper/PMI_Design_Intelligence_V03.gh) in Grasshopper for Rhino 8. Download and extract the whole repository first. Set the **Toolkit** path on the canvas to the extracted **toolkit/** folder containing **design_impact.py**, **construction_heatmap.py** and **design_optimizer.py**. This replaces the path saved on the author's computer.

### 1. Design Impact Engine — what changed?

![1. Design Impact Engine on the Grasshopper canvas](docs/figures/impact-engine-canvas.png)

Move both column sliders from **400 to 500 mm**. The engine compares the two frames, classifies each member and calculates the net concrete volume. Its **Payload** output carries the comparison into the heatmap.

![Two axonometric views show four wider columns, four indirectly affected beams and a slab of unchanged shape. Net volume increases from 12.320 to 13.510 cubic metres.](docs/figures/pmi-frame-comparison.png)

### 2. Construction Impact Heatmap — where did it change?

![2. Construction Impact Heatmap on the Grasshopper canvas](docs/figures/construction-heatmap-canvas.png)

Connect the engine's **Payload** to the heatmap's **Payload** input. Set **Mode** to **3** to colour the frame by change in net volume. The plan below labels one member of each type. At the beam ends, the wider columns occupy more of the shared space, so the net volume allocated to the beams falls slightly.

![Plan view and member-level changes. Column C01 gains 0.3065 cubic metres, beam B01 loses 0.0090 and slab S01 stays constant.](docs/figures/pmi-heatmap-mode3.png)

### 3. Multi-Objective Design Optimizer — which alternative fits the brief?

![3. Multi-Objective Design Optimizer on the Grasshopper canvas](docs/figures/design-optimizer-canvas.png)

Return to **400 mm columns** and enter `{"spacing_x":[5,6,7]}` in **SearchSpace**. For this example, enter `{"net_m3":"min","clear_bay_area_m2":"max"}` in **Objectives**, then toggle **Run** from false to true. **ParetoTable** lists the alternatives that offer a trade-off. Pick one with **SelectedScenario** and wire **SelectedPayload** to the heatmap to inspect it in Rhino.

![Three evaluated bay widths. Increasing the width from five to seven metres increases both clear bay area and net concrete volume.](docs/figures/pmi-optimizer-options.png)

## Try the duplex example

![Duplex IFC mesh alongside an isolated view of the modified elements](docs/figures/pmi-duplex-changes.png)

Download and extract the repository. The included [mesh snapshot](ifc/pmi_geometry.json) contains 154 elements from the revised duplex, including 12 marked as modified. You can inspect it immediately in Rhino 8.

1. In Grasshopper, add a **Python 3 Script** component. Paste [pmi_gh_highlight.py](ifc/pmi_gh_highlight.py) into its editor.
2. Connect a **File Path** parameter pointing to the extracted ifc/pmi_geometry.json to input **x**. Connect a **Boolean Toggle** to **y**. True highlights changes. False shows the same revised model in grey.
3. Preview the meshes from **a**. Connect a **Panel** to **out** for the element names, GlobalIds and statuses.
4. To inspect individual objects, open [pmi_rhino_bake.py](ifc/pmi_rhino_bake.py) from disk in Rhino 8 ScriptEditor and run it. Select a mesh to inspect its IFC metadata, or isolate a PMI layer. Each bake clears the objects on its dedicated PMI layers before rebuilding them. Keep unrelated geometry on separate layers.

| Display colour | Meaning |
| --- | --- |
| Grey | Unchanged element |
| Red | Changed wall |
| Orange | Changed door |
| Blue | Changed window |
| Purple | Other changed building element |

## Compare your own IFC revisions

Create a models folder next to the scripts. Place the earlier model at models/original.ifc and the newer model at models/revised.ifc. Open [pmi_rhino_run_detection.py](ifc/pmi_rhino_run_detection.py) from disk in the Rhino 8 Python 3 ScriptEditor and run it. Its package directive requests IfcOpenShell. First-time installation requires network access.

| Stage | Input and output |
| --- | --- |
| [Detect changes](ifc/detect_changes.py) | Matches IFC elements by GlobalId and checks attributes, properties, materials, assigned types and geometry. Writes data/changes.json and data/changes.csv. |
| [Export geometry](ifc/export_geometry.py) | Triangulates the revised building elements and joins their change status. Replaces pmi_geometry.json, in metres. |
| Preview or bake | Use the Grasshopper toggle for a live preview or bake the revised geometry into Rhino layers for inspection. |

## Reading the results

The comparison distinguishes added, deleted, modified and unchanged elements. Deleted elements appear in the change report. The viewport shows meshes from the revised IFC, so deleted elements and elements without a mesh have no visible geometry there. A colour can indicate a metadata change even when the shape looks identical. Matching depends on stable GlobalIds across exports.
