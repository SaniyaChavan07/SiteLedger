import { Link } from 'react-router-dom';
import './NotFoundPage.css';

export function NotFoundPage() {
  return (
    <div className='not-found'>
      <span className='not-found__code'>404</span>
      <h1 className='not-found__title'>Page not found</h1>
      <p className='not-found__message'>
        The page you are looking for does not exist.
      </p>
      <Link to='/login' className='not-found__link'>
        Go to login
      </Link>
    </div>
  );
}
