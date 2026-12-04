//! Быстрое ядро TGVC (модуль Python `tgvc._core`).
//!
//! Всё тяжёлое выполняется здесь, на всех ядрах процессора и без GIL:
//!   * `hash_files`   — хеширование файлов рабочей папки (SHA-256), нарезка
//!                      больших файлов по содержимому (FastCDC), запись объектов;
//!   * `write_pack`   — сборка пакета: шифрование AES-256-GCM уже сжатых объектов;
//!   * `open_objects` — расшифровка, распаковка и проверка объектов из пакета.
//!
//! Форматы совпадают с описанными в tgvc/objects.py и tgvc/pack.py.

use std::fs::{self, File};
use std::io::{self, BufReader, Read, Write};
use std::path::{Path, PathBuf};

use aes_gcm::aead::{Aead, KeyInit, Payload};
use aes_gcm::{Aes256Gcm, Nonce};
use pyo3::exceptions::{PyIOError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use rayon::prelude::*;
use sha2::{Digest, Sha256};

/// Файлы не больше этого размера хранятся одним блобом.
const SMALL_FILE: u64 = 4 * 1024 * 1024;
/// Параметры FastCDC: мин. 1 МБ, в среднем 4 МБ, макс. 16 МБ на кусок.
const CDC_MIN: u32 = 1 << 20;
const CDC_AVG: u32 = 4 << 20;
const CDC_MAX: u32 = 16 << 20;
/// Сколько кусков большого файла обрабатывать параллельно (ограничивает память).
const CDC_BATCH: usize = 16;
const ZSTD_LEVEL: i32 = 6;
const NONCE_LEN: usize = 12;
const PACK_MAGIC: &[u8; 8] = b"TGVCPK01";
const PACK_END: &[u8; 8] = b"TGVCEND1";

type Res<T> = Result<T, String>;

fn hex_id(raw: &[u8]) -> String {
    hex::encode(Sha256::digest(raw))
}

fn io_err(ctx: &str, e: io::Error) -> String {
    format!("{ctx}: {e}")
}

// ---- локальное хранилище объектов ------------------------------------------

struct Store {
    root: PathBuf,
}

impl Store {
    fn new(root: &str) -> Self {
        Store { root: PathBuf::from(root) }
    }

    fn path(&self, id: &str) -> PathBuf {
        self.root.join(&id[..2]).join(&id[2..])
    }

    /// Записывает уже сжатый (zstd) объект атомарно: временный файл → rename.
    fn put_frame(&self, id: &str, frame: &[u8]) -> Res<()> {
        let p = self.path(id);
        if p.exists() {
            return Ok(());
        }
        let dir = p.parent().unwrap();
        fs::create_dir_all(dir).map_err(|e| io_err("создание папки объектов", e))?;
        let mut rnd = [0u8; 6];
        getrandom::getrandom(&mut rnd).map_err(|e| e.to_string())?;
        let tmp = dir.join(format!("{}.{}.tmp", &id[2..], hex::encode(rnd)));
        {
            let mut f = File::create(&tmp).map_err(|e| io_err("запись объекта", e))?;
            f.write_all(frame).map_err(|e| io_err("запись объекта", e))?;
        }
        if let Err(e) = fs::rename(&tmp, &p) {
            let _ = fs::remove_file(&tmp);
            if !p.exists() {
                return Err(io_err("запись объекта", e));
            }
        }
        Ok(())
    }

    fn put_raw(&self, raw: &[u8]) -> Res<String> {
        let id = hex_id(raw);
        if !self.path(&id).exists() {
            let frame = zstd::bulk::compress(raw, ZSTD_LEVEL).map_err(|e| io_err("сжатие", e))?;
            self.put_frame(&id, &frame)?;
        }
        Ok(id)
    }
}

/// id объекта (и запись в хранилище, если оно задано).
fn object(store: Option<&Store>, raw: &[u8]) -> Res<String> {
    match store {
        Some(s) => s.put_raw(raw),
        None => Ok(hex_id(raw)),
    }
}

fn blob_of(data: &[u8]) -> Vec<u8> {
    let mut raw = Vec::with_capacity(data.len() + 1);
    raw.push(b'B');
    raw.extend_from_slice(data);
    raw
}

// ---- хеширование файлов ----------------------------------------------------------

fn hash_file(path: &Path, store: Option<&Store>) -> Res<(String, u64)> {
    let ctx = path.display().to_string();
    let size = fs::metadata(path).map_err(|e| io_err(&ctx, e))?.len();
    let mut f = File::open(path).map_err(|e| io_err(&ctx, e))?;

    if size <= SMALL_FILE {
        let mut raw = Vec::with_capacity(size as usize + 1);
        raw.push(b'B');
        f.read_to_end(&mut raw).map_err(|e| io_err(&ctx, e))?;
        let real = (raw.len() - 1) as u64;
        return Ok((object(store, &raw)?, real));
    }

    // Большой файл: нарезка по содержимому. При вставке/удалении данных
    // меняются только затронутые куски, остальные совпадают со старыми.
    let reader = BufReader::with_capacity(1 << 20, f);
    let mut chunker = fastcdc::v2020::StreamCDC::new(reader, CDC_MIN, CDC_AVG, CDC_MAX);
    let mut ids: Vec<String> = Vec::new();
    let mut total: u64 = 0;
    loop {
        let mut batch: Vec<Vec<u8>> = Vec::with_capacity(CDC_BATCH);
        for item in chunker.by_ref() {
            let chunk = item.map_err(|e| format!("{ctx}: {e}"))?;
            total += chunk.length as u64;
            batch.push(chunk.data);
            if batch.len() == CDC_BATCH {
                break;
            }
        }
        if batch.is_empty() {
            break;
        }
        let part: Res<Vec<String>> = batch.par_iter().map(|d| object(store, &blob_of(d))).collect();
        ids.extend(part?);
    }
    // JSON совпадает с json.dumps(..., sort_keys=True, separators=(",", ":"))
    let list: Vec<String> = ids.iter().map(|i| format!("\"{i}\"")).collect();
    let mut raw = Vec::with_capacity(32 + list.len() * 67);
    raw.push(b'L');
    raw.extend_from_slice(format!("{{\"chunks\":[{}],\"size\":{}}}", list.join(","), total).as_bytes());
    Ok((object(store, &raw)?, total))
}

/// Хеширует файлы (пути относительно root) параллельно.
/// store_dir — если задан, объекты сохраняются в локальное хранилище.
/// Возвращает [(id, размер)] в том же порядке.
#[pyfunction]
#[pyo3(signature = (root, paths, store_dir=None))]
fn hash_files(py: Python<'_>, root: String, paths: Vec<String>, store_dir: Option<String>)
              -> PyResult<Vec<(String, u64)>> {
    py.allow_threads(|| {
        let store = store_dir.as_deref().map(Store::new);
        let root = PathBuf::from(root);
        paths.par_iter().map(|rel| hash_file(&root.join(rel), store.as_ref())).collect::<Res<Vec<_>>>()
    })
    .map_err(PyIOError::new_err)
}

// ---- шифрование ----------------------------------------------------------------------

fn cipher(key: &[u8]) -> PyResult<Aes256Gcm> {
    Aes256Gcm::new_from_slice(key).map_err(|_| PyValueError::new_err("ключ должен быть 32 байта"))
}

fn encrypt(c: &Aes256Gcm, data: &[u8], aad: &[u8]) -> Res<Vec<u8>> {
    let mut nonce = [0u8; NONCE_LEN];
    getrandom::getrandom(&mut nonce).map_err(|e| e.to_string())?;
    let ct = c
        .encrypt(Nonce::from_slice(&nonce), Payload { msg: data, aad })
        .map_err(|_| "ошибка шифрования".to_string())?;
    let mut out = Vec::with_capacity(NONCE_LEN + ct.len());
    out.extend_from_slice(&nonce);
    out.extend_from_slice(&ct);
    Ok(out)
}

fn decrypt(c: &Aes256Gcm, blob: &[u8], aad: &[u8]) -> Res<Vec<u8>> {
    if blob.len() < NONCE_LEN + 16 {
        return Err("слишком короткий шифротекст".into());
    }
    c.decrypt(Nonce::from_slice(&blob[..NONCE_LEN]), Payload { msg: &blob[NONCE_LEN..], aad })
        .map_err(|_| "Не удалось расшифровать данные: неверный ключ или данные повреждены.".into())
}

// ---- пакеты -------------------------------------------------------------------------------

/// Собирает пакет из объектов локального хранилища.
///
/// Объекты в хранилище уже сжаты zstd, поэтому здесь они только шифруются
/// (параллельно) и пишутся подряд. Запись прекращается, когда пакет
/// превысил бы max_size. Возвращает (сколько объектов вошло, размер файла,
/// смещение индекса, длина индекса, индекс в JSON).
#[pyfunction]
fn write_pack(py: Python<'_>, store_dir: String, ids: Vec<String>, out_path: String, key: Vec<u8>,
              max_size: u64) -> PyResult<(usize, u64, u64, u64, String)> {
    let c = cipher(&key)?;
    py.allow_threads(|| -> Res<(usize, u64, u64, u64, String)> {
        let store = Store::new(&store_dir);
        let mut out = io::BufWriter::with_capacity(4 << 20, File::create(&out_path).map_err(|e| io_err(&out_path, e))?);
        out.write_all(PACK_MAGIC).map_err(|e| io_err(&out_path, e))?;
        let mut offset = PACK_MAGIC.len() as u64;
        let mut index: Vec<String> = Vec::new();
        let mut consumed = 0usize;
        'outer: for batch in ids.chunks(64) {
            let enc: Res<Vec<Vec<u8>>> = batch
                .par_iter()
                .map(|id| {
                    let frame = fs::read(store.path(id)).map_err(|e| io_err(&format!("объект {}", &id[..12]), e))?;
                    encrypt(&c, &frame, format!("obj:{id}").as_bytes())
                })
                .collect();
            for (id, data) in batch.iter().zip(enc?) {
                if consumed > 0 && offset + data.len() as u64 > max_size {
                    break 'outer;
                }
                out.write_all(&data).map_err(|e| io_err(&out_path, e))?;
                index.push(format!("\"{id}\":[{offset},{}]", data.len()));
                offset += data.len() as u64;
                consumed += 1;
            }
        }
        let json = format!("{{{}}}", index.join(","));
        let comp = zstd::bulk::compress(json.as_bytes(), ZSTD_LEVEL).map_err(|e| io_err("сжатие индекса", e))?;
        let idx = encrypt(&c, &comp, b"index")?;
        let idx_off = offset;
        out.write_all(&idx).map_err(|e| io_err(&out_path, e))?;
        out.write_all(&idx_off.to_le_bytes()).map_err(|e| io_err(&out_path, e))?;
        out.write_all(&(idx.len() as u64).to_le_bytes()).map_err(|e| io_err(&out_path, e))?;
        out.write_all(PACK_END).map_err(|e| io_err(&out_path, e))?;
        out.flush().map_err(|e| io_err(&out_path, e))?;
        let size = idx_off + idx.len() as u64 + 24;
        Ok((consumed, size, idx_off, idx.len() as u64, json))
    })
    .map_err(PyIOError::new_err)
}

/// Расшифровывает, распаковывает и проверяет объекты из пакета (параллельно).
///
/// items: [(id, зашифрованные байты)]. Если задан store_dir, блобы (тип B)
/// сразу сохраняются в хранилище и вместо содержимого возвращается None —
/// у блобов нет дочерних объектов, так что правило полноты не нарушается.
/// Остальные объекты возвращаются как bytes (тип + содержимое).
#[pyfunction]
#[pyo3(signature = (key, items, store_dir=None))]
fn open_objects(py: Python<'_>, key: Vec<u8>, items: Vec<(String, Vec<u8>)>, store_dir: Option<String>)
                -> PyResult<Vec<Option<PyObject>>> {
    let c = cipher(&key)?;
    let decoded = py
        .allow_threads(|| -> Res<Vec<Option<Vec<u8>>>> {
            let store = store_dir.as_deref().map(Store::new);
            items
                .par_iter()
                .map(|(id, enc)| {
                    let frame = decrypt(&c, enc, format!("obj:{id}").as_bytes())?;
                    let raw = zstd::stream::decode_all(&frame[..]).map_err(|e| io_err("распаковка", e))?;
                    if hex_id(&raw) != *id {
                        return Err(format!("Объект {} в пакете повреждён.", &id[..12]));
                    }
                    match &store {
                        Some(s) if raw.first() == Some(&b'B') => {
                            s.put_frame(id, &frame)?;
                            Ok(None)
                        }
                        _ => Ok(Some(raw)),
                    }
                })
                .collect()
        })
        .map_err(PyIOError::new_err)?;
    Ok(decoded.into_iter().map(|o| o.map(|v| PyBytes::new(py, &v).into_any().unbind())).collect())
}

/// Количество потоков, которое использует ядро.
#[pyfunction]
fn threads() -> usize {
    rayon::current_num_threads()
}

#[pymodule]
fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(hash_files, m)?)?;
    m.add_function(wrap_pyfunction!(write_pack, m)?)?;
    m.add_function(wrap_pyfunction!(open_objects, m)?)?;
    m.add_function(wrap_pyfunction!(threads, m)?)?;
    m.add("SMALL_FILE", SMALL_FILE)?;
    Ok(())
}
