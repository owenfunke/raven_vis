type AtomClusterProps = {
  labels: string[];
  tone?: "primary" | "neutral";
};

export default function AtomCluster({ labels, tone = "neutral" }: AtomClusterProps) {
  return (
    <div className="atom-cluster" aria-label={`Molecule cluster ${labels.join(" ")}`}>
      {labels.map((label, index) => (
        <div key={`${label}-${index}`} className={`atom atom-${tone} atom-${index + 1}`}>
          <span>{label}</span>
        </div>
      ))}
    </div>
  );
}
