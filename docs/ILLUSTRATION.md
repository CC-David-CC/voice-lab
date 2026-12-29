# Illustration desk

Use **Illustrate** from the author desk. Start with one passage. Write what changes in the image, who should be visible, the setting, the scale of the main subject and where captions should remain legible. The cut-paper storyboard preset is the default. The other five directions are optional. Reset wording restores the preset. Copy full prompt includes the brief, formatting requirements and the optional example when one is available.

## Why start with cut paper

We tried six directions on a miniature architecture studio with a strip of folded cardboard, a desk lamp and a paper visitor. A separate comparison used eight cut-paper prompt variants, twice each, through a text model with no tool calls. All 16 returned SVGs that could be imported and saved in AniCraft, then reopened with matching rendered frames. Some technically valid pictures made the figure so small that it was hard to see.

The most useful pair in this small visual review included an editable SVG example. Both kept the figure readable, made the lamp identifiable and showed distinct folded planes. We selected the second for a private animation proof. The preset generalizes that framing so a different story can use it. A different book, subject, model or sampling configuration could give a different result. The editable example and artwork are separate media assets.

## Keep control of the drawing

Choose a part, then a shape. Recolor the shape or drag the part. Use the numeric controls for precise movement. Undo and redo are per version and last for the current session. Approving a drawing captures its current vector source. A later edit marks it for review again. The decision is local and reversible by editing the drawing.

Save project records the drawings, prompts, notes and decisions. Keep that JSON file to continue editing. Download SVG exports the visible drawing alone. Generating another version only adds an alternate. There is no automatic upload or site integration. Opening a different saved project replaces the working copy after a prompt if unsaved changes remain.

## AniCraft example

For a 4 second scene at 24 fps use frames 0 through 95. On a fresh stage, the first frame already exists. Insert 95 more on the first layer. Layers added afterward inherit the duration. Inspect the document before changing it and again before saving. Never retry an unconfirmed edit without checking the current project.

The native server is documented in [AniCraft MCP](https://github.com/CC-David-CC/anicraft/blob/3466648aa8061c1be02d08f400b600b4163254fd/docs/mcp.md). The following is the argument to `anicraft_run_script` on an empty document.

```json
{
  "steps": [
    {"command":"doc.set_stage","params":{"width":960,"height":540,"fps":24,"background":"#12273d"}},
    {"command":"timeline.insert_frame","params":{"frame":0,"count":95}},
    {"command":"layer.new","params":{"name":"Light"}},
    {"command":"draw.ellipse","params":{"x":60,"y":40,"w":40,"h":40,"object":true,"fill":"#ffdd80"}},
    {"command":"timeline.create_motion_tween","params":{"frame":0}},
    {"command":"motion.set_key","params":{"property":"x","value":410,"frame":95}}
  ]
}
```

Use `anicraft_document` and `anicraft_render` to check frames 0, 48 and 95. Save editable source to a fresh authorized filename. On desktop use `agent_folders` to discover the project root. On a browser editor save through its own file controls. A script can leave earlier steps applied after an error. The pilot uses shared undo on one stage.

## Qualification limits

The local proof used four speaking parts from *The missing wall*, ten AniCraft layers, 522 frames at 24 fps and 21.75 seconds of audio. The lamp changes angle and the pool of light moves with the dialogue. Six sampled PNGs were byte-identical across the tested native and isolated WebAssembly editors. The visual proof is a separate render. Editing the still drawing leaves the previous movie unchanged.

Open-ended animation generation with Qwen remained inconsistent in short trials. Some runs produced extra frames, and some repeated failed calls. Check length, layer structure, movement and readback independently. The local browser test used a desktop QCodex process connected to a test bridge and a real browser editor. It did not test a deployed guest terminal, account storage or a live site. The separate AniCraft and QCodex development builds are outside this repository.
