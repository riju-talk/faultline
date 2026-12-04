import "@fontsource/space-grotesk/500.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/inter/400.css";
import "@fontsource/inter/600.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/600.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ComparePage } from "./pages/Compare";
import { ExperimentPage } from "./pages/Experiment";
import { Home } from "./pages/Home";
import { RunPage } from "./pages/Run";
import "./styles.css";

const REPO = "https://github.com/riju-talk/faultline";

function useRoute() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => { setHash(location.hash); window.scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
}

function App() {
  const [page, id] = useRoute();
  return (
    <>
      <header className="nav">
        <div className="wrap">
          <a className="logo" href="#/">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11l6-5 5 4 7-5M3 18l6-5 5 4 7-5" /></svg>
            FaultLine
          </a>
          <nav>
            <a href="#/" aria-current={!page ? "page" : undefined}>Overview</a>
            <a href="#/compare" aria-current={page === "compare" ? "page" : undefined}>Comparison</a>
            <a href={REPO}>GitHub ↗</a>
          </nav>
        </div>
      </header>
      <main>
        {page === "experiment" && id ? <ExperimentPage id={id} />
          : page === "run" && id ? <RunPage id={id} />
          : page === "compare" ? <ComparePage />
          : <Home />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
