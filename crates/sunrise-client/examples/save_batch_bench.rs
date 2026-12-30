use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicBool, AtomicIsize, Ordering::Relaxed};
static RAW: AtomicBool = AtomicBool::new(false);
static LIVE: AtomicIsize = AtomicIsize::new(0);
static PEAK: AtomicIsize = AtomicIsize::new(0);
struct Count;
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let n = LIVE.fetch_add(l.size() as isize, Relaxed) + l.size() as isize;
        PEAK.fetch_max(n, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size() as isize, Relaxed);
        unsafe { System.dealloc(p, l) }
    }
}
#[global_allocator]
static A: Count = Count;
extern crate sunrise_client_lib as sunrise_client;
use std::{collections::HashMap, hint::black_box, sync::Arc, time::Instant};
use sunrise_client::{
    biome::Biomes,
    chunk::{Chunk, block_strategy},
    containers::BlockEntity,
    items::ItemStack,
    save::{self, ChunkExtras},
};
use sunrise_core::paletted::PalettedContainer;
use {
    sunrise_core::{
        nbt,
        nbt::{Limits, Tag},
    },
    sunrise_world::{DATA_VERSION, registry::BlockRegistry},
};

type Entities = sunrise_level::block_entities::BlockEntities;
type Names = HashMap<(i32, i32, i32), Tag>;
const BLOCKS: [&str; 5] = [
    "minecraft:air",
    "minecraft:stone",
    "minecraft:chest",
    "minecraft:furnace",
    "minecraft:oak_sign",
];

fn fixture(per_chunk: usize) -> (Vec<Arc<Chunk>>, Entities, Names) {
    let mut chunks = Vec::new();
    let mut entities = Entities::default();
    let mut names = Names::new();
    let stack = ItemStack {
        item: "minecraft:stone".into(),
        count: 64,
        damage: 0,
        extra: sunrise_client::item_data::decode_components(Some(&Tag::compound([(
            "minecraft:custom_data",
            Tag::compound([("fixture", Tag::String("save batch".into()))]),
        )])))
        .1,
    };
    let mut template = Chunk::empty(0, 0);
    for s in &mut template.sections[..8] {
        Arc::make_mut(s).blocks = PalettedContainer::new(block_strategy(), 1);
    }
    for i in 0..256 {
        let x = i % 16 - 8;
        let z = i / 16 - 8;
        let mut c = template.clone();
        c.x = x;
        c.z = z;
        let mut extras = ChunkExtras::default();
        extras.root.insert("InhabitedTime".into(), Tag::Long(12000));
        for j in 0..per_chunk {
            let p = (
                x * 16 + (j % 16) as i32,
                64 + (j / 256) as i32,
                z * 16 + ((j / 16) % 16) as i32,
            );
            let (block, mut e) = match j % 4 {
                0 => (4, BlockEntity::for_block(BLOCKS[4]).unwrap()),
                1 => (3, BlockEntity::for_block(BLOCKS[3]).unwrap()),
                _ => (2, BlockEntity::Chest(vec![Some(stack.clone()); 27])),
            };
            if let BlockEntity::Furnace(f) = &mut e {
                f.items[0] = Some(stack.clone());
                f.lit_remaining = 120;
                f.cooking_timer = 45;
            }
            if let BlockEntity::Sign(s) = &mut e {
                s.front.lines[0] = "Village storage".into();
            }
            c.set(p.0 & 15, p.1, p.2 & 15, block);
            if j % 4 == 2 {
                names.insert(
                    p,
                    Tag::String(format!("Storage {x},{z}/{j}").as_str().into()),
                );
            }
            // Exercise the existing NBT overlay and saved list order as well.
            if j % 8 == 2 {
                let mut raw = save::block_entity_encode::encode(
                    p,
                    &e,
                    BLOCKS[block as usize],
                    &Default::default(),
                );
                if let Tag::Compound(map) = &mut raw {
                    map.insert(
                        "LootTable".into(),
                        Tag::String("minecraft:chests/simple_dungeon".into()),
                    );
                }
                extras.block_entity_sources.push((p, raw));
            }
            extras.block_entity_order.push(p);
            entities.insert(p, e);
        }
        if RAW.load(std::sync::atomic::Ordering::Relaxed) {
        extras.block_entities.push(Tag::compound([
            ("id", Tag::String("minecraft:end_gateway".into())),
            ("x", Tag::Int(x * 16)),
            ("y", Tag::Int(80)),
            ("z", Tag::Int(z * 16)),
            ("Age", Tag::Long(200)),
        ]));
        }
        c.saved = Some(Arc::new(extras));
        chunks.push(Arc::new(c));
    }
    (chunks, entities, names)
}

fn encoding_fixture() -> sunrise_client::Result<(BlockRegistry, Biomes)> {
    let registry = BlockRegistry::from_nbt(&Tag::compound([
        ("DataVersion", Tag::Int(DATA_VERSION)),
        (
            "states",
            Tag::List(BLOCKS.iter().map(|n| Tag::String((*n).into())).collect()),
        ),
        (
            "defaults",
            Tag::compound(
                BLOCKS
                    .iter()
                    .enumerate()
                    .map(|(i, n)| (*n, Tag::Int(i as i32))),
            ),
        ),
    ]))?;
    let temp = std::env::temp_dir().join(format!("sunrise-save-batch-{}", std::process::id()));
    let result = (|| {
        let textures = temp.join("assets/minecraft/textures/colormap");
        let biomes = temp.join("data/minecraft/worldgen/biome");
        std::fs::create_dir_all(&textures)?;
        std::fs::create_dir_all(&biomes)?;
        for name in ["grass", "foliage", "dry_foliage"] {
            let mut encoder = png::Encoder::new(
                std::fs::File::create(textures.join(format!("{name}.png")))?,
                1,
                1,
            );
            encoder.set_color(png::ColorType::Rgb);
            encoder.write_header()?.write_image_data(&[0, 128, 0])?;
        }
        std::fs::write(biomes.join("plains.json"), b"{}")?;
        Biomes::load(&sunrise_assets::resource_source::ResourceRoot::directory(
            temp.to_path_buf(),
        ))
    })();
    std::fs::remove_dir_all(&temp)?;
    Ok((registry, result?))
}

fn serialize(chunks: &[Chunk], registry: &BlockRegistry, biomes: &Biomes) -> Vec<Vec<u8>> {
    chunks
        .iter()
        .map(|c| {
            nbt::write_named(
                &save::encode(c, registry, biomes, &Default::default()),
                Limits::default(),
            )
            .unwrap()
        })
        .collect()
}

/// The best of `rounds` timings of one pass over `items`, dropping each result:
/// the estimator of uninterrupted CPU time when the machine has other work.
fn best_us<T, U>(items: &[T], mut f: impl FnMut(&T) -> U, rounds: usize) -> f64 {
    let mut best = f64::INFINITY;
    for _ in 0..rounds {
        let start = Instant::now();
        for item in items {
            black_box(f(item));
        }
        best = best.min(start.elapsed().as_secs_f64() * 1e6);
    }
    best
}


fn attach(snapshots: Vec<Chunk>, entities: &Entities) -> Vec<Chunk> {
    snapshots
        .into_iter()
        .map(|mut c| {
            let mut extras: ChunkExtras = c.saved.as_deref().cloned().unwrap_or_default();
            //SLOTS extras.block_entity_slots = entities.chunk_slots((c.x, c.z)).copied().collect();
            let _ = (&mut extras, entities);
            c.saved = Some(Arc::new(extras));
            c
        })
        .collect()
}

fn main() -> sunrise_client::Result<()> {
    let (registry, biomes) = encoding_fixture()?;
    println!("density raw store_bytes insert_us snap256_us snap1_us encode256_us save256_us save_peak_bytes nbt_bytes");
    for (density, raw) in [(0, false), (1, false), (25, false), (100, false), (100, true)] {
        RAW.store(raw, Relaxed);
        let (chunks, entities, names) = fixture(density);
        let list: Vec<_> = entities.iter().map(|(p, e)| (*p, e.clone())).collect();
        let mut insert = f64::INFINITY;
        let mut bytes = 0;
        for _ in 0..15 {
            let copy = list.clone();
            let live = LIVE.load(Relaxed);
            let start = Instant::now();
            let mut store = Entities::default();
            for (p, e) in copy {
                store.insert(p, e);
            }
            insert = insert.min(start.elapsed().as_secs_f64() * 1e6);
            bytes = LIVE.load(Relaxed) - live;
            black_box(&store);
        }
        let one = [()];
        let snap = best_us(&one, |_| save::chunks_with_block_entities(&chunks, &entities, &names), 40);
        let single = best_us(&one, |_| save::chunks_with_block_entities(&chunks[..1], &entities, &names), 200);
        let snapshots = attach(save::chunks_with_block_entities(&chunks, &entities, &names), &entities);
        let encode = best_us(&snapshots, |c| save::encode(c, &registry, &biomes, &Default::default()), 40);
        let nbt_bytes: usize = serialize(&snapshots, &registry, &biomes).iter().map(Vec::len).sum();
        drop(snapshots);
        let whole = || {
            let snapshots = attach(save::chunks_with_block_entities(&chunks, &entities, &names), &entities);
            serialize(&snapshots, &registry, &biomes)
        };
        let live = LIVE.load(Relaxed);
        PEAK.store(live, Relaxed);
        drop(black_box(whole()));
        let peak = PEAK.load(Relaxed) - live;
        let full = best_us(&one, |_| whole(), 25);
        println!("{density} {raw} {bytes} {insert:.1} {snap:.1} {single:.2} {encode:.1} {full:.1} {peak} {nbt_bytes}");
    }
    Ok(())
}
