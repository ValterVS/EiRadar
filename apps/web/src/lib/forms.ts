export function validEmail(value: string) {
  return value.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

export function validName(value: string) {
  return value.trim().length > 0 && value.trim().length <= 100;
}

export function validPassword(value: string, minimum = 12) {
  const length = Array.from(value).length;
  return length >= minimum && length <= 128;
}
