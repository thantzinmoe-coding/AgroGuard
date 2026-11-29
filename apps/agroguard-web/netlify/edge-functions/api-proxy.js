import { onRequest } from '../../functions/api/[[path]].js';

export default async function handler(request) {
  const getEnv = (key) =>
    typeof Netlify !== 'undefined' && Netlify?.env?.get
      ? Netlify.env.get(key)
      : undefined;

  return onRequest({
    request,
    env: {
      API_TARGET: getEnv('API_TARGET'),
      DISEASE_API_TARGET: getEnv('DISEASE_API_TARGET'),
    },
  });
}

export const config = {
  path: '/api/*',
};
