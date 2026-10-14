export function StatusBadge({ isUp, checked }) {
  if (!checked) {
    return <span className="badge badge-unknown">Unknown</span>;
  }
  return <span className={isUp ? "badge badge-up" : "badge badge-down"}>{isUp ? "UP" : "DOWN"}</span>;
}
