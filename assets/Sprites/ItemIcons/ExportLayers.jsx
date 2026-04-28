#target photoshop
app.bringToFront();

(function () {
    if (app.documents.length === 0) {
        alert('Open a document first.');
        return;
    }

    var doc = app.activeDocument;
    var outFolder = Folder.selectDialog('Choose an export folder');
    if (!outFolder) {
        return;
    }

    var exported = 0;
    var usedNames = {};
    var pngOptions = new PNGSaveOptions();
    pngOptions.compression = 9;
    pngOptions.interlaced = false;

    var originalVisibility = [];
    storeVisibility(doc.layers, originalVisibility);

    try {
        var artLayers = [];
        collectArtLayers(doc.layers, artLayers);

        for (var i = 0; i < artLayers.length; i++) {
            var layer = artLayers[i];
            var fileName = makeUniqueFileName(sanitizeFileName(layer.name), usedNames) + '.png';
            var file = new File(outFolder.fsName + '/' + fileName);

            hideAllLayers(doc.layers);
            showLayerPath(layer);

            doc.saveAs(file, pngOptions, true, Extension.LOWERCASE);
            exported++;
        }
    } finally {
        restoreVisibility(doc.layers, originalVisibility);
    }

    alert('Exported ' + exported + ' layer(s) to:\n' + outFolder.fsName);

    function collectArtLayers(layers, out) {
        for (var i = 0; i < layers.length; i++) {
            var layer = layers[i];
            if (layer.typename === 'ArtLayer') {
                out.push(layer);
            } else if (layer.typename === 'LayerSet') {
                collectArtLayers(layer.layers, out);
            }
        }
    }

    function storeVisibility(layers, out) {
        for (var i = 0; i < layers.length; i++) {
            var layer = layers[i];
            out.push({ layer: layer, visible: layer.visible });
            if (layer.typename === 'LayerSet') {
                storeVisibility(layer.layers, out);
            }
        }
    }

    function restoreVisibility(layers, state) {
        for (var i = 0; i < state.length; i++) {
            try {
                state[i].layer.visible = state[i].visible;
            } catch (e) {}
        }
    }

    function hideAllLayers(layers) {
        for (var i = 0; i < layers.length; i++) {
            var layer = layers[i];
            try {
                layer.visible = false;
            } catch (e) {}
            if (layer.typename === 'LayerSet') {
                hideAllLayers(layer.layers);
            }
        }
    }

    function showLayerPath(layer) {
        var current = layer;
        while (current) {
            try {
                current.visible = true;
            } catch (e) {}
            current = current.parent;
            if (!current || current.typename === 'Document') {
                break;
            }
        }
        try {
            layer.visible = true;
        } catch (e) {}
    }

    function sanitizeFileName(name) {
        return name.replace(/[\\\/\:\*\?\"\<\>\|]/g, '_').replace(/\s+$/g, '');
    }

    function makeUniqueFileName(baseName, used) {
        var name = baseName.length > 0 ? baseName : 'layer';
        var candidate = name;
        var index = 2;
        while (used[candidate]) {
            candidate = name + '_' + index;
            index++;
        }
        used[candidate] = true;
        return candidate;
    }
})();
