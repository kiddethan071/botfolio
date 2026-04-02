export default function ErrorMessage({ message, onRetry, className = '' }) {
  return (
    <div className={`rounded-md bg-dk-loss/10 border border-dk-loss/30 p-4 ${className}`}>
      <div className="flex items-start gap-3">
        <span className="text-dk-loss text-lg leading-none">&#x26A0;</span>
        <div className="flex-1">
          <p className="text-sm text-dk-loss">{message}</p>
          {onRetry && (
            <button
              onClick={onRetry}
              className="mt-2 text-sm font-medium text-dk-loss/80 underline hover:text-dk-loss"
            >
              Try again
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
