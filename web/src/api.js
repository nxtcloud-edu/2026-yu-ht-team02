// server.py의 JSON API를 부른다. 오류 응답은 {"error"}로 오므로 그 글로 Error를 낸다.

async function read(res) {
  const data = await res.json();
  if (!res.ok) {
    // 상태 코드와 응답 본문을 남긴다. 예: 제품이 이미 있으면 409와 그 제품 번호(productId)가 온다.
    const error = new Error(data.error || res.statusText);
    error.status = res.status;
    error.data = data;
    throw error;
  }
  return data;
}

export async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  return read(res);
}

// 사진 파일을 본문 그대로 보낸다. 서버가 파일 앞부분으로 형식을 다시 확인한다.
export async function uploadPhoto(file) {
  const res = await fetch("/api/photos", { method: "POST", headers: { "Content-Type": file.type }, body: file });
  return read(res);
}
