import 'server-only';
import { BACKEND_API } from './backendApi.server';
import { getOverviewPageSnapshots } from './overviewSnapshots';

export function getOverviewSnapshots() {
    return getOverviewPageSnapshots(BACKEND_API);
}
