import { Navigate } from 'react-router-dom';

// Keep the existing global navbar destination while using separate directory routes.
export default function Drivers() {
    return <Navigate to="/drivers/current" replace />;
}
