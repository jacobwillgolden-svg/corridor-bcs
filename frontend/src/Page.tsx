import { StrictMode } from "react";
import App from "./App";
import { ErrorBoundary } from "./ErrorBoundary";
import { FIRST } from "./hall/first";
import { Still } from "./ui/Scene";

export const Page = () => (
  <StrictMode>
    <ErrorBoundary
      instead={
        <main className="hero page-broken">
          <div className="hall">
            <div className="hero-soft" />
            <Still files={FIRST} className="first" />
          </div>
          <div className="hero-shade" />
          <div className="hero-copy" role="alert">
            <h1>The payments desk closed for a moment</h1>
            <p className="hero-line">Reload the page to open it again. No money moves here, real or simulated, without a clear yes.</p>
            <div className="start-row">
              <button type="button" className="primary" onClick={() => window.location.reload()}>
                Reload
              </button>
            </div>
          </div>
        </main>
      }
    >
      <App />
    </ErrorBoundary>
  </StrictMode>
);
