import './ErrorBanner.css';

interface ErrorBannerProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorBanner({ message, onRetry }: ErrorBannerProps) {
  return (
    <div className='error-banner' role='alert'>
      <p className='error-banner__text'>{message}</p>
      {onRetry && (
        <button className='error-banner__retry' onClick={onRetry} type='button'>
          Try again
        </button>
      )}
    </div>
  );
}
