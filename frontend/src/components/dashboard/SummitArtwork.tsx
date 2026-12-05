import '../../styles/summit.css';

/** Decorative screen-printed Matterhorn landscape for the workspace cover. */
export function SummitArtwork() {
  return (
    <div className="summit-artwork" aria-hidden="true">
      <span className="summit-artwork__orbit" />
      <span className="summit-artwork__sun" />
      <span className="summit-artwork__landscape" />
      <span className="summit-artwork__register summit-artwork__register--left" />
      <span className="summit-artwork__register summit-artwork__register--right" />
    </div>
  );
}
