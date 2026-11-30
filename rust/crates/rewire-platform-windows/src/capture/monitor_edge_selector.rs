//! Select a real monitor's exposed outer edge, without inspecting any window.
use std::io;
use std::ptr::{null, null_mut};
use windows_sys::Win32::Foundation::{LPARAM, POINT, RECT};
use windows_sys::Win32::Graphics::Gdi::{EnumDisplayMonitors, HDC, HMONITOR};

pub(super) fn parking_point(origin: POINT) -> io::Result<POINT> {
    let mut monitors = Vec::<RECT>::new();
    // SAFETY: enumeration is synchronous; the callback receives a live vector
    // and a monitor rectangle valid for the duration of that callback.
    let success = unsafe {
        EnumDisplayMonitors(
            null_mut(),
            null(),
            Some(collect_monitor),
            (&mut monitors as *mut Vec<RECT>) as LPARAM,
        )
    };
    if success == 0 {
        return Err(io::Error::last_os_error());
    }
    select_edge(origin, &monitors).ok_or_else(|| io::Error::other("No display monitor available"))
}

unsafe extern "system" fn collect_monitor(
    _: HMONITOR,
    _: HDC,
    rect: *mut RECT,
    data: LPARAM,
) -> i32 {
    // SAFETY: supplied by the synchronous enumeration above.
    let (monitors, rect) = unsafe { (&mut *(data as *mut Vec<RECT>), &*rect) };
    if rect.left < rect.right && rect.top < rect.bottom {
        monitors.push(*rect);
    }
    1
}

fn contains(rect: &RECT, point: POINT) -> bool {
    point.x >= rect.left
        && point.x < rect.right
        && point.y >= rect.top
        && point.y < rect.bottom
}

fn midpoint(start: i32, end: i32) -> i32 {
    (i64::from(start) + (i64::from(end) - i64::from(start)) / 2) as i32
}

fn bottom_edge(rect: &RECT) -> POINT {
    POINT {
        x: midpoint(rect.left, rect.right),
        y: rect.bottom - 1,
    }
}

fn right_edge(rect: &RECT) -> POINT {
    POINT {
        x: rect.right - 1,
        y: midpoint(rect.top, rect.bottom),
    }
}

fn select_edge(origin: POINT, monitors: &[RECT]) -> Option<POINT> {
    let bottom = monitors.iter().map(|rect| rect.bottom).max()?;
    let right = monitors.iter().map(|rect| rect.right).max()?;
    // Prefer an exposed outer edge on the monitor the cursor already occupies.
    // Never park in a gap between monitors or at an internal shared boundary.
    if let Some(current) = monitors.iter().find(|rect| contains(rect, origin)) {
        if current.bottom == bottom {
            return Some(bottom_edge(current));
        }
        if current.right == right {
            return Some(right_edge(current));
        }
    }
    // If the current display is enclosed by others, select a real bottommost
    // display, nearest horizontally to the original cursor position.
    monitors
        .iter()
        .filter(|rect| rect.bottom == bottom)
        .min_by_key(|rect| (i64::from(midpoint(rect.left, rect.right)) - i64::from(origin.x)).abs())
        .map(bottom_edge)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rect(left: i32, top: i32, right: i32, bottom: i32) -> RECT {
        RECT { left, top, right, bottom }
    }

    #[test]
    fn single_display_uses_bottom_edge() {
        let point = select_edge(POINT { x: 10, y: 10 }, &[rect(0, 0, 1920, 1080)]).unwrap();
        assert_eq!((point.x, point.y), (960, 1079));
    }

    #[test]
    fn negative_monitor_coordinates_are_supported() {
        let displays = [rect(-1920, 0, 0, 1080), rect(0, 0, 1920, 1080)];
        let point = select_edge(POINT { x: -100, y: 200 }, &displays).unwrap();
        assert_eq!((point.x, point.y), (-960, 1079));
    }

    #[test]
    fn stacked_displays_do_not_park_on_shared_edge() {
        let displays = [rect(0, -1080, 1920, 0), rect(0, 0, 1920, 1080)];
        let point = select_edge(POINT { x: 100, y: -200 }, &displays).unwrap();
        assert_eq!((point.x, point.y), (1919, -540));
    }

    #[test]
    fn enclosed_display_uses_a_real_outer_display_not_a_gap() {
        let displays = [
            rect(0, 0, 100, 100),
            rect(100, 0, 200, 100),
            rect(0, 100, 100, 200),
        ];
        let point = select_edge(POINT { x: 50, y: 50 }, &displays).unwrap();
        assert_eq!((point.x, point.y), (50, 199));
    }

    #[test]
    fn empty_display_list_is_rejected() {
        assert!(select_edge(POINT { x: 0, y: 0 }, &[]).is_none());
    }
}
