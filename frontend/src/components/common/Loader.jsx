export default function Loader({ size = 'md', text = 'Loading...' }) {
  const sizeMap = {
    sm: 'w-5 h-5 border-2',
    md: 'w-8 h-8 border-[3px]',
    lg: 'w-12 h-12 border-4',
  };

  return (
    <div className="flex flex-col items-center justify-center p-8 gap-3 text-center">
      <div
        className={`${sizeMap[size] || sizeMap.md} rounded-full border-[#09090B] border-t-transparent animate-spin`}
      />
      {text && <p className="text-xs text-[#71717A] font-medium tracking-wide">{text}</p>}
    </div>
  );
}
