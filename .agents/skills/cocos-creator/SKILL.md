---
name: cocos-creator
description: >-
  Inspect, edit, validate, preview, and debug Cocos Creator projects using the Cocos MCP server (Funplay Cocos MCP).
  Activate when working with scenes, nodes, prefabs, assets, UI components, TypeScript scripts, editor state, or runtime preview in Cocos Creator.
---

# Cocos Creator MCP Integration Guide

This guide describes how to interact with Cocos Creator 3.8+ via the Model Context Protocol (MCP).

## Operating Loop

1. **Establish context**:
   - Inspect editor state and active scene using `get_project_info`, `get_scene_info`, or `get_hierarchy`.
   - Resolve node UUIDs, component names, and asset URLs (`db://assets/...`) before mutating.
2. **Choose the execution surface**:
   - **Scene context** (`execute_javascript` with `context: "scene"`): Directly access `cc.director.getScene()`, active nodes, components, physics, and runtime game state.
   - **Editor context** (`execute_javascript` with `context: "editor"`): Directly access Cocos `Editor` APIs (`Editor.Message`, `Editor.Project`, asset database `Editor.Message.request('asset-db', ...)`).
   - **Focused MCP tools**: Use dedicated tools for standard actions (e.g. `create_node`, `add_component`, `set_component_property`, `capture_scene_screenshot`).
3. **Save and Validate**:
   - Save changes using `save_current_scene`.
   - Run diagnostics using `run_script_diagnostics`.
   - Capture preview or scene screenshots using `capture_scene_screenshot` or `capture_preview_screenshot`.

## Key MCP Tools

### 1. Script Execution
- `execute_javascript`: Run arbitrary JS code in `"scene"` or `"editor"` context.
  - Scene context example:
    ```javascript
    const scene = cc.director.getScene();
    return { name: scene.name, childrenCount: scene.children.length };
    ```
  - Editor context example:
    ```javascript
    return { projectPath: Editor.Project.path };
    ```

### 2. Scene & Hierarchy Management
- `get_scene_info`: Get active scene details and root nodes.
- `get_hierarchy`: Query node tree with filtering.
- `find_nodes`: Search for nodes by name, path, or component.
- `inspect_node`: Inspect node transform, active status, layers, and attached components.
- `create_node`: Create a new node in the hierarchy.
- `delete_node`: Remove a node.
- `set_node_transform`: Modify position, rotation, and scale.
- `save_current_scene`: Persist scene modifications to disk.

### 3. Components
- `list_components`: List components attached to a node.
- `inspect_component`: View properties and current values of a component.
- `add_component`: Attach a component (e.g., `cc.Sprite`, `cc.Label`, `cc.RigidBody2D`, custom scripts).
- `set_component_property`: Update specific fields on a component.

### 4. Assets & Prefabs
- `list_assets`: Query project assets with filtering by type (`cc.Prefab`, `cc.SpriteFrame`, `cc.AudioClip`, etc.).
- `inspect_asset`: Get asset metadata and UUID.
- `list_prefabs`: List available prefabs.
- `create_prefab_instance`: Instantiate a prefab into the active scene.
- `apply_prefab_instance`: Save modifications back to the prefab asset.

### 5. UI & Media
- `create_canvas`: Set up a 2D UI Canvas.
- `create_label`: Create text label node.
- `create_button`: Create interactive button.
- `create_sprite`: Create 2D sprite.

### 6. Screenshots & Diagnostics
- `capture_scene_screenshot`: Capture an editor scene view screenshot.
- `capture_preview_screenshot`: Capture runtime game preview.
- `run_script_diagnostics`: Run TypeScript compilation check across project scripts.
- `get_recent_logs`: View recent Cocos Creator editor console logs.

## Safety Guidelines
- Never edit raw `.scene` or `.prefab` JSON directly if the editor is running; use MCP scene APIs so Cocos handles UUID mapping and undo snapshots.
- After modifying assets or scripts, trigger asset refresh (`refresh_assets`) and verify diagnostics.
