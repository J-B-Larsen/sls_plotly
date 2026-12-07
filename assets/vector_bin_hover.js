// The heatmap supplies counts and tooltips. Outline the cell under the pointer
// independently so hovering a card can still show its own tooltip.
(() => {
    let highlight;
    function clear() {
        highlight?.remove();
        highlight = null;
    }

    document.addEventListener("pointermove", (event) => {
        const drag = event.target.closest("#patch-vector .nsewdrag");
        const plot = drag?.closest(".js-plotly-plot");
        const heatmap = plot?.data?.[0];
        if (event.buttons || heatmap?.type !== "heatmap") {
            clear();
            return;
        }

        const box = drag.getBoundingClientRect();
        const {xaxis, yaxis} = plot._fullLayout;
        const size = 200 / heatmap.z.length;
        function bounds(pixel, pixels, start, end) {
            const value = start + pixel / pixels * (end - start);
            if (value < -100 || value > 100) return null;
            const index = Math.min(heatmap.z.length - 1, Math.floor((value + 100) / size));
            const edge = -100 + index * size;
            return [edge, edge + size].map(v =>
                Math.max(0, Math.min(pixels, (v - start) / (end - start) * pixels))
            );
        }
        const x = bounds(event.clientX - box.left, box.width, ...xaxis.range);
        const y = bounds(event.clientY - box.top, box.height, yaxis.range[1], yaxis.range[0]);
        if (!x || !y) {
            clear();
            return;
        }

        if (!highlight || highlight.parentNode !== plot) {
            clear();
            highlight = document.createElement("div");
            highlight.className = "vector-bin-highlight";
            plot.appendChild(highlight);
        }
        const origin = plot.getBoundingClientRect();
        Object.assign(highlight.style, {
            left: (box.left - origin.left + x[0]) + "px",
            top: (box.top - origin.top + y[1]) + "px",
            width: (x[1] - x[0]) + "px",
            height: (y[0] - y[1]) + "px",
        });
    });
    document.addEventListener("pointerout", (event) => {
        if (event.target.closest("#patch-vector .nsewdrag")) clear();
    });
})();
