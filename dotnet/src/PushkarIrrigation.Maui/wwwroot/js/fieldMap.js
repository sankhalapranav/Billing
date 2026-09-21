// JS-interop backend for FieldMap.razor -- a real Leaflet map, the same
// library (and satellite/OSM tile sources) Python's own frontend uses
// (frontend/src/features/map/FieldMap.tsx). BlazorWebView hosts a real
// Chromium browser context, so this is a genuine interactive map, not a
// simulation -- click-to-place-corner, satellite/street toggle, marker
// + polygon overlay, fly-to on search or a manually-typed coordinate.
window.pushkarFieldMap = (function () {
    const instances = {};
    const MIN_CLICK_ZOOM = 15; // below this a click can be tens/hundreds of metres off

    function init(elementId, dotNetRef, lat, lon, satellite) {
        const map = L.map(elementId).setView([lat, lon], 16);
        const layers = {
            satellite: L.tileLayer(
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                { attribution: "Tiles &copy; Esri" }),
            street: L.tileLayer(
                "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
                { attribution: "&copy; OpenStreetMap contributors" }),
        };
        (satellite ? layers.satellite : layers.street).addTo(map);

        map.on("click", function (e) {
            if (map.getZoom() < MIN_CLICK_ZOOM) {
                dotNetRef.invokeMethodAsync("OnMapTooFarOut");
                return;
            }
            dotNetRef.invokeMethodAsync("OnMapClick", e.latlng.lat, e.latlng.lng);
        });

        instances[elementId] = { map, layers, activeLayer: satellite ? "satellite" : "street", markers: [], polygon: null };
    }

    function setTileLayer(elementId, satellite) {
        const state = instances[elementId];
        if (!state) return;
        const target = satellite ? "satellite" : "street";
        if (state.activeLayer === target) return;
        state.map.removeLayer(state.layers[state.activeLayer]);
        state.layers[target].addTo(state.map);
        state.activeLayer = target;
    }

    // points: array of {lat, lng}
    function setCorners(elementId, points) {
        const state = instances[elementId];
        if (!state) return;
        state.markers.forEach(m => state.map.removeLayer(m));
        state.markers = points.map(p => L.marker([p.lat, p.lng]).addTo(state.map));
        if (state.polygon) { state.map.removeLayer(state.polygon); state.polygon = null; }
        if (points.length >= 3) {
            state.polygon = L.polygon(points.map(p => [p.lat, p.lng]), { color: "#0a9f7c" }).addTo(state.map);
        }
    }

    function flyTo(elementId, lat, lon, minZoom) {
        const state = instances[elementId];
        if (!state) return;
        state.map.flyTo([lat, lon], Math.max(state.map.getZoom(), minZoom || 18));
    }

    function destroy(elementId) {
        const state = instances[elementId];
        if (!state) return;
        state.map.remove();
        delete instances[elementId];
    }

    return { init, setTileLayer, setCorners, flyTo, destroy };
})();
