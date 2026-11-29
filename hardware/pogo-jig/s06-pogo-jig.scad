/*
 * S06 PCB pogo-pin jig. Dimensions are in millimeters.
 * PCB coordinates start at the upper-left corner of the 45 mm square
 * in the reference photo, with USB at +Y.
 *
 * Print with the flat face down. Tuck the left edge of the PCB under the
 * two fixed hooks, then press the other edges past the flexible catches.
 */

/* [Output] */
part = "jig"; // [jig, bore_fit_strip]

/* [PCB fit] */
edge_clearance = 0.25;
pcb_thickness = 1.6;
catch_clearance = 0.25;
locator_depth = 6.0;   // Distance from the PCB seating face to the feet.
sleeve_tip_gap = 1.0;

/* [Pin guides] */
pin_bore = 1.60;
plate_thickness = 2.0;
guide_projection = 6.0;
guide_tip_diameter = 2.9;
guide_root_diameter = 3.9;
bridge_width = 4.8;

/* [Retaining clips] */
fixed_hook_depth = 1.15;    // Underlap from the PCB edge.
flex_hook_depth = 1.00;
hook_nose_height = 0.70;
flex_stem_thickness = 1.15;

/* [Hidden] */
board_size = 45;
rail_width = 3.2;
frame_margin = edge_clearance + rail_width;
guide_length = guide_projection + plate_thickness;
seat_height = guide_length + sleeve_tip_gap;
seat_overlap = 0.95;
foot_height = seat_height + locator_depth;
fit_strip_thickness = 4.0;

tx1 = [9.906, 12.383];
rx1 = [11.970, 11.035];
gnd = [27.496, 17.496]; // Ground beside the wireless module.
tx_rx_pitch = norm(rx1 - tx1);
shared_wall_target = 0.45;
bridge_path = [[-0.75, 13.45], tx1, rx1, gnd, [board_size + 0.75, 18.65]];

module rounded_square(size, radius) {
    hull() {
        for (x = [radius, size - radius], y = [radius, size - radius])
            translate([x, y]) circle(r = radius, $fn = 48);
    }
}

module bridge_profile() {
    for (i = [0 : len(bridge_path) - 2]) {
        hull() {
            translate(bridge_path[i]) circle(d = bridge_width, $fn = 48);
            translate(bridge_path[i + 1]) circle(d = bridge_width, $fn = 48);
        }
    }
}

module bridge_plate() {
    linear_extrude(height = plate_thickness) {
        difference() {
            translate([-frame_margin, -frame_margin])
                rounded_square(board_size + 2 * frame_margin, 3.2);
            translate([-edge_clearance, -edge_clearance])
                rounded_square(board_size + 2 * edge_clearance, 0.8);
        }
        bridge_profile();
    }
}

module extruded_section(profile, length) {
    rotate([90, 0, 0])
        linear_extrude(height = length, center = true)
            polygon(profile);
}

module board_catch(width, depth) {
    inner = -edge_clearance;
    root = inner - 0.48;
    shelf = seat_height + pcb_thickness + catch_clearance;
    bevel_start = shelf + hook_nose_height;
    end = bevel_start + 1.2 * (depth - inner);
    // The flat face carries the pin load. The bevel guides the PCB past it.
    extruded_section([
        [root, shelf],
        [depth, shelf],
        [depth, bevel_start],
        [inner, end],
        [root, end]
    ], width);
}

module fixed_leg(width) {
    inner = -edge_clearance;
    outer = -frame_margin + 0.2;
    taper = min(0.4, locator_depth / 2);
    extruded_section([
        [outer, plate_thickness - 0.3],
        [inner, plate_thickness - 0.3],
        [inner, foot_height - taper],
        [inner - taper, foot_height],
        [outer, foot_height]
    ], width);
}

module flexible_leg(width) {
    inner = -edge_clearance;
    outer = inner - flex_stem_thickness;
    extruded_section([
        [outer - 0.35, plate_thickness - 0.30],
        [inner, plate_thickness - 0.30],
        [inner, foot_height],
        [outer - 1.10, foot_height],
        [outer - 1.10, foot_height - 0.75],
        [outer, foot_height - 1.85],
        [outer, plate_thickness + 0.65]
    ], width);
}

module seating_lip(width) {
    start = -edge_clearance - 0.45;
    extruded_section([
        [start, seat_height - (seat_overlap - start)],
        [seat_overlap, seat_height],
        [start, seat_height]
    ], width);
}

module edge_stop(width, seat = false, flexible = false) {
    if (flexible)
        flexible_leg(width);
    else
        fixed_leg(width);
    if (seat)
        seating_lip(width);
    board_catch(width, flexible ? flex_hook_depth : fixed_hook_depth);
}

module pcb_locators() {
    translate([0, 7.65, 0]) edge_stop(2.30, seat = true);
    translate([0, 37.70, 0]) edge_stop(2.65, seat = true);

    translate([board_size, 22.30, 0])
        rotate([0, 0, 180]) edge_stop(4.40, seat = true, flexible = true);
    translate([board_size, 27.20, 0])
        rotate([0, 0, 180]) edge_stop(4.00, flexible = true);
    // Both catches on the right release together.
    translate([board_size + edge_clearance + 0.20, 22.30, foot_height - 0.75])
        cube([1.80, 4.90, 0.75]);

    translate([22.50, 0, 0])
        rotate([0, 0, 90]) edge_stop(4.50, flexible = true);
    // This catch sits beside the USB connector and its recess.
    translate([28.40, board_size, 0])
        rotate([0, 0, -90]) edge_stop(2.55, flexible = true);
}

module pin_hole(center, diameter, length, relief_limit = 0.20) {
    radius = diameter / 2;
    entrance_relief = min(relief_limit, 0.20);
    exit_relief = min(relief_limit, 0.12);
    lead = min(0.25, length / 5);
    exit = min(0.15, length / 5);
    translate(center)
        rotate_extrude($fn = 72)
            polygon([
                [0, -0.10],
                [radius + entrance_relief, -0.10],
                [radius + entrance_relief, 0],
                [radius, lead],
                [radius, length - exit],
                [radius + exit_relief, length],
                [radius + exit_relief, length + 0.10],
                [0, length + 0.10]
            ]);
}

module tx_rx_holes(diameter, length) {
    assert(diameter > 0 && diameter < tx_rx_pitch, "TX1 and RX1 need separate bores");
    relief = max(0, (tx_rx_pitch - diameter - shared_wall_target) / 2);
    pin_hole(tx1, diameter, length, relief);
    pin_hole(rx1, diameter, length, relief);
}

module sleeve(center) {
    translate([center[0], center[1], plate_thickness - 0.15])
        cylinder(h = guide_projection + 0.15, d1 = guide_root_diameter,
                 d2 = guide_tip_diameter, $fn = 72);
}

module jig() {
    translate([frame_margin, frame_margin, 0])
        difference() {
            union() {
                bridge_plate();
                hull() {
                    sleeve(tx1);
                    sleeve(rx1);
                }
                sleeve(gnd);
                pcb_locators();
            }
            tx_rx_holes(pin_bore, guide_length);
            pin_hole(gnd, pin_bore, guide_length);
        }
}

module fit_pair_profile(span) {
    midpoint = (tx1 + rx1) / 2;
    translate(-midpoint)
        intersection() {
            bridge_profile();
            translate(midpoint) square([span, 10], center = true);
        }
}

module bore_fit_strip() {
    sizes = [1.6, 1.7, 1.8, 1.9, 2.0];
    labels = ["1.6", "1.7", "1.8", "1.9", "2.0"];
    spacing = 10;
    span = spacing + 0.10;
    strip_length = span + (len(sizes) - 1) * spacing;
    midpoint = (tx1 + rx1) / 2;
    difference() {
        linear_extrude(height = fit_strip_thickness) {
            translate([0.40, 7.10]) square([strip_length - 0.80, 4.20]);
            for (i = [0 : len(sizes) - 1]) {
                translate([span / 2 + i * spacing, 4.0]) fit_pair_profile(span);
                translate([i * spacing + 0.5, 5.70]) square([1.30, 1.65]);
            }
        }
        for (i = [0 : len(sizes) - 1]) {
            cell_x = span / 2 + i * spacing;
            translate([cell_x - midpoint[0], 4.0 - midpoint[1], 0])
                tx_rx_holes(sizes[i], fit_strip_thickness);
            translate([cell_x, 9.20, fit_strip_thickness - 0.55])
                linear_extrude(height = 0.65)
                    text(labels[i], size = 2.65, font = "Liberation Sans:style=Bold",
                         halign = "center", valign = "center");
        }
    }
}

if (part == "bore_fit_strip")
    bore_fit_strip();
else
    jig();
