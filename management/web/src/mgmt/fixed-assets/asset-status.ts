import { assetText } from '../text';
import type { FixedAsset } from './api';

export function assetStatus(asset: FixedAsset): string {
	if (asset.voided) return assetText.statusVoid;
	if (asset.disposed_on !== null) return assetText.statusDisposed;
	return assetText.statusActive;
}
