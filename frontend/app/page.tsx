const highlights = [
  { label: "Container setup", detail: "Define the space you need to fill", icon: "01" },
  { label: "Package inventory", detail: "Add box sizes and quantities", icon: "02" },
  { label: "Packing workspace", detail: "Explore a clear 3D arrangement", icon: "03" },
];

export default function Home() {
  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#home" aria-label="PackSmart home">
          <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
          <span>pack<span className="brand-light">smart</span></span>
        </a>
        <span className="phase-label"><span className="status-dot" /> PROJECT INITIALIZATION</span>
      </header>

      <section className="hero" id="home">
        <div className="hero-copy">
          <p className="eyebrow">A clearer way to pack</p>
          <h1>Make every<br /><span>space count.</span></h1>
          <p className="intro">Plan smarter package arrangements with a workspace designed to make every dimension easier to understand.</p>
          <div className="launch-status"><span className="status-dot" /> Foundation is ready to build on</div>
        </div>

        <div className="preview" aria-label="Illustration of a container and packages">
          <div className="preview-topline"><span>PACKING WORKSPACE</span><span className="preview-index">01 / 03</span></div>
          <div className="scene">
            <div className="floor-grid" />
            <div className="container-frame">
              <div className="box box-one"><span>BOX 01</span></div>
              <div className="box box-two"><span>BOX 02</span></div>
              <div className="box box-three"><span>BOX 03</span></div>
              <div className="box box-four"><span>BOX 04</span></div>
            </div>
            <div className="axis axis-x">LENGTH <span>→</span></div>
            <div className="axis axis-y">WIDTH <span>→</span></div>
            <div className="measure measure-height">HEIGHT <span>↕</span></div>
            <div className="scene-note"><span className="scene-note-icon">↗</span><span>SPACE, MADE VISIBLE<small>3D workspace preview</small></span></div>
          </div>
          <div className="preview-footer"><span>Container 01</span><span className="footer-divider" /><span>Arrangement preview</span><span className="footer-live">READY</span></div>
        </div>
      </section>

      <section className="steps" aria-labelledby="steps-title">
        <div className="steps-heading"><div><p className="eyebrow">The PackSmart workflow</p><h2 id="steps-title">From dimensions to a better fit.</h2></div><span className="steps-count">01 — 03</span></div>
        <div className="step-grid">{highlights.map((item) => <article className="step-card" key={item.icon}><span className="step-icon">{item.icon}</span><div><h3>{item.label}</h3><p>{item.detail}</p></div><span className="step-arrow">↗</span></article>)}</div>
      </section>

      <footer className="page-footer"><span>PACKSMART <span className="footer-muted">· PROJECT FOUNDATION</span></span><span>Thoughtful packing starts here.</span></footer>
    </main>
  );
}
