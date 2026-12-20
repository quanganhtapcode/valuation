import 'server-only';
import { BACKEND_API } from '../api/backend.server';
import { getOverviewPageSnapshots } from './snapshots';

export function getOverviewSnapshots() {
    return getOverviewPageSnapshots(BACKEND_API);
}
