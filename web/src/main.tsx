import "@fontsource/space-grotesk/500.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/inter/400.css";
import "@fontsource/inter/600.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/600.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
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
        <a className="logo" href="#/">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 2 6 13h5l-2 9 9-12h-5z" /></svg>
          <span>Fault<b>Line</b></span>
        </a>
        <nav>
          <a href="#/" aria-current={!page ? "page" : undefined}>Overview</a>
          <a href={REPO}>GitHub</a>
        </nav>
      </header>
      <main>
        {page === "experiment" && id ? <ExperimentPage id={id} />
          : page === "run" && id ? <RunPage id={id} />
          : <Home />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
