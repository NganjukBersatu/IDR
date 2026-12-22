import { request } from '../api';

export type Permission = { key: string; label: string; explanation: string };
export type PermissionGroup = { key: string; label: string; permissions: Permission[] };
export type Role = { id: string; name: string; owner: boolean; permissions: string[]; members: number };
export type Member = { id: string; account_id: string; name: string; role_id: string; role_name: string; owner: boolean; outlet_ids: string[]; you: boolean };
export type Candidate = { pos_user_id: string; name: string; outlet_id: string | null; management_access: boolean };

export const membersApi = {
	permissions: (): Promise<PermissionGroup[]> => request('GET', '/permissions'),
	roles: (): Promise<Role[]> => request('GET', '/roles'),
	createRole: (name: string, permissions: string[]): Promise<Role> => request('POST', '/roles', { name, permissions }),
	changeRole: (id: string, name: string, permissions: string[]): Promise<Role> => request('PUT', `/roles/${id}`, { name, permissions }),
	members: (): Promise<Member[]> => request('GET', '/members'),
	candidates: (): Promise<Candidate[]> => request('GET', '/members/candidates'),
	refreshCandidates: (): Promise<void> => request('POST', '/members/candidates:refresh'),
	invite: (posUserId: string, roleId: string, outletIds: string[]): Promise<void> => request('POST', '/members', { pos_user_id: posUserId, role_id: roleId, outlet_ids: outletIds }),
	change: (id: string, roleId: string, outletIds: string[]): Promise<void> => request('PUT', `/members/${id}`, { role_id: roleId, outlet_ids: outletIds }),
	revoke: (id: string): Promise<void> => request('DELETE', `/members/${id}`)
};
