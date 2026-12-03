export const base = import.meta.env.BASE_URL.replace(/\/$/, '');
export const url = (p = '') => `${base}/${p}`.replace(/\/+$/, '/');
export const repo = 'https://github.com/mrdarrengriffin/string-light-driver';
