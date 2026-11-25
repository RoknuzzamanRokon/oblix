export type AdminMe = {
  id: number;
  email: string;
  full_name: string;
  status: string;
  roles: string[];
  permissions: string[];
  last_login_at: string | null;
};

export type LoginResponse = {
  admin: AdminMe;
  csrf_token: string;
  expires_at: string;
};
