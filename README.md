# PMI IFC Change Viewer

Which parts of a building changed between two IFC deliveries? This Rhino 8 and Grasshopper tool lets architects locate revised elements in 3D, read their IFC identifiers and isolate them on Rhino layers.

![Axonometric comparison of the 400 and 500 mm column designs, with direct and indirect effects highlighted](pmi-frame-comparison.png)

## Open the team's Grasshopper definition

Open [PMI_Design_Intelligence_V03.gh](PMI_Design_Intelligence_V03.gh) in Grasshopper for Rhino 8. Download and extract the whole repository first. Set the **Toolkit** path on the canvas to the extracted folder containing **design_impact.py**, **construction_heatmap.py** and **design_optimizer.py**. This replaces the path saved on the author's computer.

The **Design Impact Engine** compares frame dimensions, the **Construction Impact Heatmap** visualizes affected elements and contacts, and the **Multi-Objective Design Optimizer** evaluates candidate frame configurations. For the reference example, change the two column dimensions from 400 mm to 500 mm and inspect the direct and indirect changes in the summary. The IFC duplex example below is a separate workflow.

## Try the duplex example

![Duplex IFC mesh alongside an isolated view of the modified elements](pmi-duplex-changes.png)

Download and extract the repository. The included [mesh snapshot](pmi_geometry.json) contains 154 elements from the revised duplex, including 12 marked as modified. You can inspect it immediately in Rhino 8.

1. In Grasshopper, add a **Python 3 Script** component. Paste [pmi_gh_highlight.py](pmi_gh_highlight.py) into its editor.
2. Connect a **File Path** parameter pointing to the extracted pmi_geometry.json to input **x**. Connect a **Boolean Toggle** to **y**. True highlights changes. False shows the same revised model in grey.
3. Preview the meshes from **a**. Connect a **Panel** to **out** for the element names, GlobalIds and statuses.
4. To inspect individual objects, open [pmi_rhino_bake.py](pmi_rhino_bake.py) from disk in Rhino 8 ScriptEditor and run it. Select a mesh to inspect its IFC metadata, or isolate a PMI layer. Each bake clears the objects on its dedicated PMI layers before rebuilding them. Keep unrelated geometry on separate layers.

| Display colour | Meaning |
| --- | --- |
| Grey | Unchanged element |
| Red | Changed wall |
| Orange | Changed door |
| Blue | Changed window |
| Purple | Other changed building element |

## Compare your own IFC revisions

Create a models folder next to the scripts. Place the earlier model at models/original.ifc and the newer model at models/revised.ifc. Open [pmi_rhino_run_detection.py](pmi_rhino_run_detection.py) from disk in the Rhino 8 Python 3 ScriptEditor and run it. Its package directive requests IfcOpenShell. First-time installation requires network access.

| Stage | Input and output |
| --- | --- |
| [Detect changes](detect_changes.py) | Matches IFC elements by GlobalId and checks attributes, properties, materials, assigned types and geometry. Writes data/changes.json and data/changes.csv. |
| [Export geometry](export_geometry.py) | Triangulates the revised building elements and joins their change status. Replaces pmi_geometry.json, in metres. |
| Preview or bake | Use the Grasshopper toggle for a live preview or bake the revised geometry into Rhino layers for inspection. |

## Reading the results

The comparison distinguishes added, deleted, modified and unchanged elements. Deleted elements appear in the change report. The viewport shows meshes from the revised IFC, so deleted elements and elements without a mesh have no visible geometry there. A colour can indicate a metadata change even when the shape looks identical. Matching depends on stable GlobalIds across exports.
