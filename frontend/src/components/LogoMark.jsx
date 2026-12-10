export default function LogoMark({ size = 40, className = "" }) {
  return (
    <div
      className={`inline-flex items-center justify-center overflow-hidden rounded-xl border border-[rgba(34,197,255,0.35)] bg-[#050b1f] shadow-[0_0_16px_rgba(34,197,255,0.28)] shrink-0 ${className}`}
      style={{ width: size, height: size }}
    >
      <img
        src="/logo.png"
        alt="CareerGPT logo"
        className="h-full w-full object-cover"
      />
    </div>
  );
}
