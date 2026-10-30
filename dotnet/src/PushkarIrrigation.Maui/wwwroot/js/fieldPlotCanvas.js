// Interactive "ग्राफ आराखडा" canvas -- see FieldPlotCanvas.razor and
// FieldPlot.cs's own doc comment for the data model this draws.
// Coordinate convention: plot-local metres, origin at the south-west
// corner, x increases east (width), y increases north (length) -- the
// same frame FieldLayoutDocument.cs's SVG export uses, so a plot drawn
// here and the PDF printed from it agree with each other.
window.pkFieldPlotCanvas = (function () {
    const MARGIN_PX = 40;
    const state = {};

    function toPx(ctx, xM, yM) {
        return {
            x: MARGIN_PX + xM * ctx.scalePxPerM,
            // Canvas y grows downward; plot y (north) should grow upward.
            y: MARGIN_PX + (ctx.lengthM - yM) * ctx.scalePxPerM,
        };
    }

    function toMeters(ctx, xPx, yPx) {
        const xM = (xPx - MARGIN_PX) / ctx.scalePxPerM;
        const yM = ctx.lengthM - (yPx - MARGIN_PX) / ctx.scalePxPerM;
        return {
            x: Math.min(Math.max(xM, 0), ctx.widthM),
            y: Math.min(Math.max(yM, 0), ctx.lengthM),
        };
    }

    function pointLabel(type) {
        const labels = {
            well: 'W', borewell: 'B', pond: 'P', pump: 'PM', bypass: 'BY',
            venturi: 'V', fert_tank: 'FT', cock: 'C', flush: 'F',
            screen_filter: 'SF', sand_filter: 'SA', disc_filter: 'D',
            end_connector: 'EC', hydrant: 'H',
        };
        return labels[type] || '?';
    }

    function lineColor(type) {
        if (type === 'mainline') return '#1f3d2e';
        if (type === 'submain') return '#b45309';
        return '#2563eb'; // lateral
    }

    function draw(canvasId) {
        const ctx = state[canvasId];
        if (!ctx) return;
        const g = ctx.canvas.getContext('2d');
        const widthPx = MARGIN_PX * 2 + ctx.widthM * ctx.scalePxPerM;
        const heightPx = MARGIN_PX * 2 + ctx.lengthM * ctx.scalePxPerM;
        ctx.canvas.width = widthPx;
        ctx.canvas.height = heightPx;

        g.clearRect(0, 0, widthPx, heightPx);

        // Plot boundary.
        g.fillStyle = '#eaf6ef';
        g.strokeStyle = '#1f3d2e';
        g.lineWidth = 1.5;
        const topLeft = toPx(ctx, 0, ctx.lengthM);
        g.fillRect(topLeft.x, topLeft.y, ctx.widthM * ctx.scalePxPerM, ctx.lengthM * ctx.scalePxPerM);
        g.strokeRect(topLeft.x, topLeft.y, ctx.widthM * ctx.scalePxPerM, ctx.lengthM * ctx.scalePxPerM);

        // Auto-spaced lateral guide lines (same spacing the printed
        // sketch uses) -- drawn faint, under whatever the user places.
        if (ctx.rowSpacingM > 0) {
            g.strokeStyle = '#bfdbfe';
            g.lineWidth = 1;
            for (let y = ctx.rowSpacingM; y < ctx.lengthM; y += ctx.rowSpacingM) {
                const a = toPx(ctx, 0, y);
                const b = toPx(ctx, ctx.widthM, y);
                g.beginPath();
                g.moveTo(a.x, a.y);
                g.lineTo(b.x, b.y);
                g.stroke();
            }
        }

        // Placed elements.
        for (const el of ctx.elements) {
            if (el.x2 !== null && el.x2 !== undefined) {
                const a = toPx(ctx, el.x, el.y);
                const b = toPx(ctx, el.x2, el.y2);
                g.strokeStyle = lineColor(el.type);
                g.lineWidth = el.type === 'mainline' ? 3 : el.type === 'submain' ? 2.5 : 2;
                g.beginPath();
                g.moveTo(a.x, a.y);
                g.lineTo(b.x, b.y);
                g.stroke();
            } else {
                const p = toPx(ctx, el.x, el.y);
                g.fillStyle = '#0e9f6e';
                g.strokeStyle = '#0a2e26';
                g.lineWidth = 1;
                g.beginPath();
                g.arc(p.x, p.y, 8, 0, Math.PI * 2);
                g.fill();
                g.stroke();
                g.fillStyle = '#ffffff';
                g.font = 'bold 9px sans-serif';
                g.textAlign = 'center';
                g.textBaseline = 'middle';
                g.fillText(pointLabel(el.type), p.x, p.y);
            }
        }

        // Pending line start marker.
        if (ctx.pendingStart) {
            const p = toPx(ctx, ctx.pendingStart.x, ctx.pendingStart.y);
            g.strokeStyle = '#e11d48';
            g.lineWidth = 2;
            g.beginPath();
            g.arc(p.x, p.y, 10, 0, Math.PI * 2);
            g.stroke();
        }

        // Dimension labels.
        g.fillStyle = '#1f3d2e';
        g.font = '11px sans-serif';
        g.textAlign = 'center';
        g.fillText(`${ctx.lengthM.toFixed(1)} m`, MARGIN_PX + (ctx.widthM * ctx.scalePxPerM) / 2, MARGIN_PX - 12);
        g.save();
        g.translate(14, MARGIN_PX + (ctx.lengthM * ctx.scalePxPerM) / 2);
        g.rotate(-Math.PI / 2);
        g.fillText(`${ctx.widthM.toFixed(1)} m`, 0, 0);
        g.restore();
    }

    return {
        init(canvasId, dotNetRef, data) {
            const canvas = document.getElementById(canvasId);
            if (!canvas) return;

            const ctx = {
                canvas, dotNetRef,
                lengthM: data.lengthM, widthM: data.widthM,
                rowSpacingM: data.rowSpacingM, scalePxPerM: data.scalePxPerM,
                elements: data.elements || [], pendingStart: null,
                locked: data.locked,
            };
            state[canvasId] = ctx;

            ctx.clickHandler = function (ev) {
                if (ctx.locked) return;
                const rect = canvas.getBoundingClientRect();
                const m = toMeters(ctx, ev.clientX - rect.left, ev.clientY - rect.top);
                dotNetRef.invokeMethodAsync('OnCanvasClick', m.x, m.y);
            };
            canvas.addEventListener('click', ctx.clickHandler);

            draw(canvasId);
        },

        update(canvasId, data) {
            const ctx = state[canvasId];
            if (!ctx) return;
            ctx.lengthM = data.lengthM;
            ctx.widthM = data.widthM;
            ctx.rowSpacingM = data.rowSpacingM;
            ctx.scalePxPerM = data.scalePxPerM;
            ctx.elements = data.elements || [];
            ctx.pendingStart = data.pendingStart || null;
            ctx.locked = data.locked;
            draw(canvasId);
        },

        dispose(canvasId) {
            const ctx = state[canvasId];
            if (!ctx) return;
            ctx.canvas.removeEventListener('click', ctx.clickHandler);
            delete state[canvasId];
        },
    };
})();
