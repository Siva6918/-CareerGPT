export default function Script({ children, className = "" }) {
  return (
    <span className={`font-ballet inline-block leading-none tracking-wide ${className}`}>
      {children}
    </span>
  );
}
