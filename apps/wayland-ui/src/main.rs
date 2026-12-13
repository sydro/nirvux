// SPDX-License-Identifier: GPL-3.0-only
//! Drawing and touch prototype as a Wayland xdg-shell client.

use std::error::Error;
use std::fs::File;
use std::io::{self, Seek, SeekFrom, Write};
use std::os::fd::AsFd;

use wayland_client::{
    Connection, Dispatch, QueueHandle, WEnum, delegate_noop,
    protocol::{
        wl_buffer, wl_compositor, wl_pointer, wl_registry, wl_seat, wl_shm, wl_shm_pool,
        wl_surface, wl_touch,
    },
};
use wayland_protocols::xdg::shell::client::{xdg_surface, xdg_toplevel, xdg_wm_base};

const WIDTH: usize = 1280;
const HEIGHT: usize = 800;
const FONT_W: usize = 14;
const FONT_H: usize = 24;
const FONT: &[u8] = include_bytes!("../../rust-ui/font.bin");

fn color(red: u8, green: u8, blue: u8) -> u16 {
    (u16::from(red >> 3) << 11) | (u16::from(green >> 2) << 5) | u16::from(blue >> 3)
}

struct Canvas {
    pixels: Vec<u16>,
}

impl Canvas {
    fn new() -> Self {
        let mut canvas = Self {
            pixels: vec![0; WIDTH * HEIGHT],
        };
        canvas.draw_ui();
        canvas.status(0, 0, 0);
        canvas
    }

    fn pixel(&mut self, x: usize, y: usize, value: u16) {
        if x < WIDTH && y < HEIGHT {
            self.pixels[y * WIDTH + x] = value;
        }
    }

    fn rect(&mut self, x: usize, y: usize, width: usize, height: usize, value: u16) {
        for row in y..y.saturating_add(height).min(HEIGHT) {
            for col in x..x.saturating_add(width).min(WIDTH) {
                self.pixel(col, row, value);
            }
        }
    }

    fn circle(&mut self, x: i32, y: i32, radius: i32, value: u16) {
        for dy in -radius..=radius {
            for dx in -radius..=radius {
                if dx * dx + dy * dy <= radius * radius && x + dx >= 0 && y + dy >= 0 {
                    self.pixel((x + dx) as usize, (y + dy) as usize, value);
                }
            }
        }
    }

    fn stroke(&mut self, from: (usize, usize), to: (usize, usize), value: u16) {
        let dx = to.0 as i32 - from.0 as i32;
        let dy = to.1 as i32 - from.1 as i32;
        let steps = dx.abs().max(dy.abs()).max(1);
        for step in (0..=steps).step_by(3) {
            self.circle(
                from.0 as i32 + dx * step / steps,
                from.1 as i32 + dy * step / steps,
                9,
                value,
            );
        }
        self.circle(to.0 as i32, to.1 as i32, 9, value);
    }

    fn text(&mut self, x: usize, y: usize, message: &str, value: u16, scale: usize) {
        for (index, letter) in message.bytes().enumerate() {
            if !(32..=126).contains(&letter) {
                continue;
            }
            let start = (letter as usize - 32) * FONT_W * FONT_H;
            for row in 0..FONT_H {
                for col in 0..FONT_W {
                    if FONT[start + row * FONT_W + col] != 0 {
                        self.rect(
                            x + index * FONT_W * scale + col * scale,
                            y + row * scale,
                            scale,
                            scale,
                            value,
                        );
                    }
                }
            }
        }
    }

    fn draw_ui(&mut self) {
        self.rect(0, 0, WIDTH, HEIGHT, color(9, 19, 32));
        self.rect(0, 0, WIDTH, 105, color(16, 44, 66));
        self.rect(0, 104, WIDTH, 3, color(0, 190, 186));
        self.text(24, 21, "B8000-F / RUST", color(240, 250, 250), 2);
        self.rect(930, 24, 150, 58, color(20, 112, 128));
        self.rect(1090, 24, 160, 58, color(144, 52, 72));
        self.text(943, 40, "PULISCI", color(255, 255, 255), 1);
        self.text(1129, 40, "ESCI", color(255, 255, 255), 1);
        self.text(
            30,
            116,
            "TOCCA E DISEGNA SULLO SCHERMO",
            color(112, 220, 218),
            1,
        );
        self.rect(25, 151, 1230, 531, color(37, 73, 91));
        self.rect(30, 156, 1220, 521, color(16, 29, 42));
        self.rect(0, 704, WIDTH, 96, color(16, 44, 66));
    }

    fn status(&mut self, touches: u32, x: i32, y: i32) {
        self.rect(25, 718, 1210, 40, color(16, 44, 66));
        self.text(
            30,
            731,
            &format!("TOCCHI: {touches}   X: {x}   Y: {y}"),
            color(240, 250, 250),
            1,
        );
    }

    fn write_rows(
        &self,
        file: &mut File,
        size: (usize, usize),
        first: usize,
        end: usize,
    ) -> io::Result<(usize, usize)> {
        let (width, height) = size;
        let first_out = first * height / HEIGHT;
        let end_out = (end * height).div_ceil(HEIGHT).min(height);
        let mut bytes = Vec::with_capacity((end_out - first_out) * width * 4);
        for y in first_out..end_out {
            let source_row = y * HEIGHT / height;
            for x in 0..width {
                let pixel = self.pixels[source_row * WIDTH + x * WIDTH / width];
                let red = ((pixel >> 11) & 0x1f) as u8;
                let green = ((pixel >> 5) & 0x3f) as u8;
                let blue = (pixel & 0x1f) as u8;
                bytes.extend_from_slice(&[
                    (blue << 3) | (blue >> 2),
                    (green << 2) | (green >> 4),
                    (red << 3) | (red >> 2),
                    0xff,
                ]);
            }
        }
        file.seek(SeekFrom::Start((first_out * width * 4) as u64))?;
        file.write_all(&bytes)?;
        Ok((first_out, end_out))
    }
}

struct ShmSlot {
    file: File,
    buffer: wl_buffer::WlBuffer,
    busy: bool,
    dirty: Option<(usize, usize)>,
}

struct State {
    running: bool,
    configured: bool,
    pending_render: bool,
    frames: u32,
    touches: u32,
    samples: u32,
    base_surface: Option<wl_surface::WlSurface>,
    wm_base: Option<xdg_wm_base::XdgWmBase>,
    xdg_surface: Option<xdg_surface::XdgSurface>,
    shm: Option<wl_shm::WlShm>,
    render_size: (usize, usize),
    desired_size: (usize, usize),
    generation: usize,
    slots: Vec<ShmSlot>,
    retired_slots: Vec<(usize, ShmSlot)>,
    canvas: Canvas,
    active_touch: Option<i32>,
    pointer_down: bool,
    pointer_position: (i32, i32),
    action_armed: bool,
    last_point: Option<(usize, usize)>,
}

impl State {
    fn new() -> Self {
        Self {
            running: true,
            configured: false,
            pending_render: true,
            frames: 0,
            touches: 0,
            samples: 0,
            base_surface: None,
            wm_base: None,
            xdg_surface: None,
            shm: None,
            render_size: (0, 0),
            desired_size: (WIDTH, HEIGHT),
            generation: 0,
            slots: Vec::new(),
            retired_slots: Vec::new(),
            canvas: Canvas::new(),
            active_touch: None,
            pointer_down: false,
            pointer_position: (0, 0),
            action_armed: false,
            last_point: None,
        }
    }

    fn mark_dirty(&mut self, first: usize, end: usize) {
        if first >= end {
            return;
        }
        for slot in &mut self.slots {
            slot.dirty = Some(match slot.dirty {
                Some((old_first, old_end)) => (old_first.min(first), old_end.max(end)),
                None => (first, end),
            });
        }
        self.pending_render = true;
    }

    fn start(&mut self, x: i32, y: i32) {
        self.touches += 1;
        self.action_armed = true;
        self.last_point = None;
        self.point(x, y);
        self.action_armed = false;
    }

    fn stop(&mut self) {
        self.action_armed = false;
        self.last_point = None;
    }

    fn point(&mut self, x: i32, y: i32) {
        let (screen_width, screen_height) = self.render_size;
        let point = (
            (x.max(0) as usize * WIDTH / screen_width.max(1)).min(WIDTH - 1),
            (y.max(0) as usize * HEIGHT / screen_height.max(1)).min(HEIGHT - 1),
        );
        self.samples += 1;
        if self.action_armed && point.1 < 105 && point.0 >= 930 {
            if point.0 < 1080 {
                self.canvas.draw_ui();
                self.mark_dirty(0, HEIGHT);
            } else if point.0 >= 1090 {
                self.running = false;
            }
            self.action_armed = false;
            self.last_point = None;
        } else if (156..677).contains(&point.1) {
            let previous = self.last_point.unwrap_or(point);
            self.canvas.stroke(previous, point, color(0, 220, 193));
            self.mark_dirty(
                previous.1.min(point.1).saturating_sub(9),
                (previous.1.max(point.1) + 10).min(HEIGHT),
            );
            self.last_point = Some(point);
        }
        self.canvas
            .status(self.touches, point.0 as i32, point.1 as i32);
        self.mark_dirty(718, 758);
    }

    fn init_xdg(&mut self, qh: &QueueHandle<Self>) {
        let wm_base = self.wm_base.as_ref().unwrap();
        let surface = self.base_surface.as_ref().unwrap();
        let xdg_surface = wm_base.get_xdg_surface(surface, qh, ());
        let toplevel = xdg_surface.get_toplevel(qh, ());
        toplevel.set_title("B8000-F Rust Wayland".into());
        toplevel.set_app_id("b8000-wayland-ui".into());
        toplevel.set_fullscreen(None);
        surface.commit();
        self.xdg_surface = Some(xdg_surface);
    }

    fn add_shm_slots(
        &mut self,
        shm: &wl_shm::WlShm,
        qh: &QueueHandle<Self>,
        size: (usize, usize),
    ) -> io::Result<()> {
        let (width, height) = size;
        let shm_size = width * height * 4;
        for index in 0..2 {
            let file = tempfile::tempfile()?;
            file.set_len(shm_size as u64)?;
            let pool = shm.create_pool(file.as_fd(), shm_size as i32, qh, ());
            let buffer = pool.create_buffer(
                0,
                width as i32,
                height as i32,
                (width * 4) as i32,
                wl_shm::Format::Xrgb8888,
                qh,
                self.generation * 2 + index,
            );
            pool.destroy();
            self.slots.push(ShmSlot {
                file,
                buffer,
                busy: false,
                dirty: Some((0, HEIGHT)),
            });
        }
        self.render_size = size;
        Ok(())
    }

    fn render(&mut self, qh: &QueueHandle<Self>) -> io::Result<()> {
        if !self.configured || !self.pending_render {
            return Ok(());
        }
        if self.render_size != self.desired_size {
            let Some(shm) = self.shm.clone() else {
                return Ok(());
            };
            for (index, slot) in self.slots.drain(..).enumerate() {
                if slot.busy {
                    self.retired_slots.push((self.generation * 2 + index, slot));
                } else {
                    slot.buffer.destroy();
                }
            }
            self.generation += 1;
            self.add_shm_slots(&shm, qh, self.desired_size)?;
        }
        let Some(surface) = self.base_surface.as_ref() else {
            return Ok(());
        };
        let Some(slot) = self.slots.iter_mut().find(|slot| !slot.busy) else {
            return Ok(());
        };
        let (first, end) = slot.dirty.take().unwrap_or((0, HEIGHT));
        let (first_out, end_out) =
            self.canvas
                .write_rows(&mut slot.file, self.render_size, first, end)?;
        surface.attach(Some(&slot.buffer), 0, 0);
        surface.damage(
            0,
            first_out as i32,
            self.render_size.0 as i32,
            (end_out - first_out) as i32,
        );
        surface.commit();
        slot.busy = true;
        self.pending_render = false;
        self.frames += 1;
        if self.frames == 1 {
            println!(
                "WAYLAND_UI_START size={}x{} shm=xrgb8888",
                self.render_size.0, self.render_size.1
            );
        }
        Ok(())
    }
}

impl Dispatch<wl_registry::WlRegistry, ()> for State {
    fn event(
        state: &mut Self,
        registry: &wl_registry::WlRegistry,
        event: wl_registry::Event,
        _: &(),
        _: &Connection,
        qh: &QueueHandle<Self>,
    ) {
        if let wl_registry::Event::Global {
            name,
            interface,
            version,
        } = event
        {
            match interface.as_str() {
                "wl_compositor" => {
                    let compositor =
                        registry.bind::<wl_compositor::WlCompositor, _, _>(name, 1, qh, ());
                    state.base_surface = Some(compositor.create_surface(qh, ()));
                    if state.wm_base.is_some() && state.xdg_surface.is_none() {
                        state.init_xdg(qh);
                    }
                }
                "wl_shm" => {
                    state.shm = Some(registry.bind::<wl_shm::WlShm, _, _>(name, 1, qh, ()));
                }
                "wl_seat" => {
                    registry.bind::<wl_seat::WlSeat, _, _>(name, version.min(5), qh, ());
                }
                "xdg_wm_base" => {
                    state.wm_base =
                        Some(registry.bind::<xdg_wm_base::XdgWmBase, _, _>(name, 1, qh, ()));
                    if state.base_surface.is_some() && state.xdg_surface.is_none() {
                        state.init_xdg(qh);
                    }
                }
                _ => {}
            }
        }
    }
}

delegate_noop!(State: ignore wl_compositor::WlCompositor);
delegate_noop!(State: ignore wl_surface::WlSurface);
delegate_noop!(State: ignore wl_shm::WlShm);
delegate_noop!(State: ignore wl_shm_pool::WlShmPool);

impl Dispatch<wl_buffer::WlBuffer, usize> for State {
    fn event(
        state: &mut Self,
        _: &wl_buffer::WlBuffer,
        event: wl_buffer::Event,
        slot_id: &usize,
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        if let wl_buffer::Event::Release = event {
            if *slot_id / 2 == state.generation {
                if let Some(slot) = state.slots.get_mut(*slot_id % 2) {
                    slot.busy = false;
                }
            } else if let Some(position) =
                state.retired_slots.iter().position(|(id, _)| id == slot_id)
            {
                let (_, slot) = state.retired_slots.swap_remove(position);
                slot.buffer.destroy();
            }
        }
    }
}

impl Dispatch<xdg_wm_base::XdgWmBase, ()> for State {
    fn event(
        _: &mut Self,
        base: &xdg_wm_base::XdgWmBase,
        event: xdg_wm_base::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        if let xdg_wm_base::Event::Ping { serial } = event {
            base.pong(serial);
        }
    }
}

impl Dispatch<xdg_surface::XdgSurface, ()> for State {
    fn event(
        state: &mut Self,
        surface: &xdg_surface::XdgSurface,
        event: xdg_surface::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        if let xdg_surface::Event::Configure { serial } = event {
            surface.ack_configure(serial);
            state.configured = true;
            state.pending_render = true;
        }
    }
}

impl Dispatch<xdg_toplevel::XdgToplevel, ()> for State {
    fn event(
        state: &mut Self,
        _: &xdg_toplevel::XdgToplevel,
        event: xdg_toplevel::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        match event {
            xdg_toplevel::Event::Configure { width, height, .. } if width > 0 && height > 0 => {
                state.desired_size = (width as usize, height as usize);
                state.pending_render = true;
            }
            xdg_toplevel::Event::Close => state.running = false,
            _ => {}
        }
    }
}

impl Dispatch<wl_seat::WlSeat, ()> for State {
    fn event(
        state: &mut Self,
        seat: &wl_seat::WlSeat,
        event: wl_seat::Event,
        _: &(),
        _: &Connection,
        qh: &QueueHandle<Self>,
    ) {
        if let wl_seat::Event::Capabilities {
            capabilities: WEnum::Value(capabilities),
        } = event
        {
            if capabilities.contains(wl_seat::Capability::Touch) {
                seat.get_touch(qh, ());
            }
            if capabilities.contains(wl_seat::Capability::Pointer) {
                seat.get_pointer(qh, ());
            }
        }
        let _ = state;
    }
}

impl Dispatch<wl_touch::WlTouch, ()> for State {
    fn event(
        state: &mut Self,
        _: &wl_touch::WlTouch,
        event: wl_touch::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        match event {
            wl_touch::Event::Down { id, x, y, .. } if state.active_touch.is_none() => {
                state.active_touch = Some(id);
                state.start(x as i32, y as i32);
            }
            wl_touch::Event::Motion { id, x, y, .. } if state.active_touch == Some(id) => {
                state.point(x as i32, y as i32);
            }
            wl_touch::Event::Up { id, .. } if state.active_touch == Some(id) => {
                state.active_touch = None;
                state.stop();
            }
            wl_touch::Event::Cancel => {
                state.active_touch = None;
                state.stop();
            }
            _ => {}
        }
    }
}

impl Dispatch<wl_pointer::WlPointer, ()> for State {
    fn event(
        state: &mut Self,
        _: &wl_pointer::WlPointer,
        event: wl_pointer::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        match event {
            wl_pointer::Event::Enter {
                surface_x,
                surface_y,
                ..
            }
            | wl_pointer::Event::Motion {
                surface_x,
                surface_y,
                ..
            } => {
                state.pointer_position = (surface_x as i32, surface_y as i32);
                if state.pointer_down {
                    state.point(state.pointer_position.0, state.pointer_position.1);
                }
            }
            wl_pointer::Event::Button {
                button: 0x110,
                state: WEnum::Value(wl_pointer::ButtonState::Pressed),
                ..
            } => {
                state.pointer_down = true;
                state.start(state.pointer_position.0, state.pointer_position.1);
            }
            wl_pointer::Event::Button {
                button: 0x110,
                state: WEnum::Value(wl_pointer::ButtonState::Released),
                ..
            } => {
                state.pointer_down = false;
                state.stop();
            }
            wl_pointer::Event::Leave { .. } => {
                state.pointer_down = false;
                state.stop();
            }
            _ => {}
        }
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let conn = Connection::connect_to_env()?;
    let mut event_queue = conn.new_event_queue();
    conn.display().get_registry(&event_queue.handle(), ());
    let mut state = State::new();
    while state.running {
        event_queue.blocking_dispatch(&mut state)?;
        state.render(&event_queue.handle())?;
    }
    println!(
        "WAYLAND_UI_DONE touches={} samples={} frames={}",
        state.touches, state.samples, state.frames
    );
    Ok(())
}
