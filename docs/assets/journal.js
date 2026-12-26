// Draws each .chart from the plotly JSON in its page, as it scrolls into view.
// Anything that fails goes into the red bar at the top of the page.
(function () {
  function fail(message) {
    var bar = document.getElementById("errors");
    bar.hidden = false;
    var item = document.createElement("li");
    item.textContent = message;
    document.getElementById("error-list").appendChild(item);
  }
  window.addEventListener("error", function (event) { fail("script: " + event.message); });
  var charts = document.querySelectorAll(".chart");
  if (!charts.length) { return; }
  if (typeof Plotly === "undefined") {
    fail("plotly.js did not load from its CDN; charts need an internet connection.");
    return;
  }
  var config = {displaylogo: false, responsive: true, modeBarButtonsToRemove: ["lasso2d", "select2d"]};
  function draw(element) {
    try {
      var figure = JSON.parse(document.getElementById(element.dataset.figure).textContent);
      Plotly.newPlot(element, figure.data, figure.layout, config);
    } catch (error) {
      fail("chart " + element.dataset.figure + ": " + error);
    }
  }
  if (!("IntersectionObserver" in window)) { charts.forEach(draw); return; }
  var observer = new IntersectionObserver(function (seen) {
    seen.forEach(function (entry) {
      if (entry.isIntersecting) { observer.unobserve(entry.target); draw(entry.target); }
    });
  }, {rootMargin: "400px"});
  charts.forEach(function (element) { observer.observe(element); });
})();
