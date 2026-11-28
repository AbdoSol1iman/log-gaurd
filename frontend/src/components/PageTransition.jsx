export default function PageTransition({ children, className = "" }) {
  const classes = className ? `page-transition ${className}` : "page-transition";
  return <div className={classes}>{children}</div>;
}
