// Field names mirror the backend contracts (fooddata_api/contracts/fooddata_contracts.py).

// The signed-in user. Id is the backend's [dbo].[Users].Id.
export type User = {
  Id: number;
  Email: string | null;
  Name: string | null;
};

// Response of /auth/google and /auth/apple.
export type SessionResponse = {
  token: string;
  user: User;
};
