(function () {
    "use strict";

    const GRAPH_ID = "comparison-heatmap";
    const HIGHLIGHT_CLASS = "heatmap-axis-hover";

    function clearHighlights(plot) {
        plot.querySelectorAll(".xtick text, .ytick text").forEach((tick) => {
            tick.classList.remove(HIGHLIGHT_CLASS);
        });
    }

    function highlightTicks(plot, xValue, yValue) {
        clearHighlights(plot);

        plot.querySelectorAll(".xtick text").forEach((tick) => {
            if (tick.textContent === String(xValue)) {
                tick.classList.add(HIGHLIGHT_CLASS);
            }
        });

        plot.querySelectorAll(".ytick text").forEach((tick) => {
            if (tick.textContent === String(yValue)) {
                tick.classList.add(HIGHLIGHT_CLASS);
            }
        });
    }

    function attach() {
        const wrapper = document.getElementById(GRAPH_ID);
        if (!wrapper) {
            return;
        }

        const plot = wrapper.querySelector(".js-plotly-plot");
        if (!plot || plot.dataset.axisHoverBound === "true" || !plot.on) {
            return;
        }

        plot.dataset.axisHoverBound = "true";
        plot.on("plotly_hover", (event) => {
            const point = event && event.points && event.points[0];
            if (point) {
                highlightTicks(plot, point.x, point.y);
            }
        });
        plot.on("plotly_unhover", () => clearHighlights(plot));
    }

    const observer = new MutationObserver(attach);
    observer.observe(document.documentElement, {childList: true, subtree: true});

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", attach, {once: true});
    } else {
        attach();
    }
})();
