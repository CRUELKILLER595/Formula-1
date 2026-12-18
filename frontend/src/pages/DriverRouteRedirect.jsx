import { Navigate, useParams } from 'react-router-dom';

// Backward-compatible links: /drivers/ANT and /drivers/legacy-ayrton-senna.
export default function DriverRouteRedirect() {
    const { id = '' } = useParams();
    const target = id.startsWith('legacy-')
        ? `/drivers/legacy/${encodeURIComponent(id)}`
        : `/drivers/current/${encodeURIComponent(id)}`;
    return <Navigate to={target} replace />;
}
