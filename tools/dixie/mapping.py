"""Which Dixie (DKL2) frame replaces each entry of Diddy's DKL1 animation lists.

MAP[state] = list of segments, in list order, covering the whole Diddy list for that state:
    ("anim", anim_id, [frames...], count[, {"dx": n | {frame: n}}])  -> `count` entries, frames resampled
                                           to count, optional horizontal shift of the layout (per frame)
    ("scale", anim_id, frame, [percent...]) -> scaled-down copies of one Dixie frame (swap shrink/grow)
    ("keep", count)                        -> leave Diddy's entries (their graphics stay reserved)
    ("frames", [(anim, frame, dy, dx, rot), ...]) -> one entry each, frame rotated (0 / 90 clockwise) and moved
                                           (dy, dx in DKL1 metasprite coordinates, DY not added)
    ("art", [name, ...])                   -> one entry each, hand-made frame tools/dixie/art/<name>.txt
Diddy list lengths: tools/dixie/inventory.py (states $16/$17 and $19/$23 and $1B/$29 share a list).

Diddy segment meanings come from recording ($C600.$C601) per action (docs/plan.md, Animations table).
"""

MAP = {
    # ground: walk 00-0B, turn 0C-0F, run 10-16, idle/fidget 17-28 (1B-1F also play after landing)
    0x28: [
        ("anim", 0x22, [0, 1, 2, 3, 4, 5, 6, 7], 12),
        ("anim", 0x27, [1], 4),            # DKL2 shows 27.01 for the whole turn
        ("anim", 0x23, [0, 1, 2, 3, 4, 5, 6, 7], 7),
        ("anim", 0x24, [0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 0, 1, 2], 18),
    ],
    # air: rising 00-08, apex 09, falling 0A-10, cannon spin 11-24, Diddy's 25-2E kept, helicopter 2F-33
    0x29: [
        ("anim", 0x26, [2, 3, 4, 5, 6, 7, 8, 8, 8], 9),
        ("anim", 0x26, [0x0A], 1),
        ("anim", 0x26, [9, 0x0A, 0x0A, 0x0A, 0x0D, 0x0E, 0x0F], 7),
        # 11-22: spinning (shot from a barrel cannon, state $1B uses $13-$22): DKL2's curled spin $32
        # (the same frames the 20-entry segment had: frame i*8//20)
        # 12: NOT spin: the first falling frame after walking off a ledge or the checkpoint respawn (00:21A3 takes
        # it from the Kong page +$1C; Diddy's is hunched, carrying on from his respawn crouch) -> her falling
        # pose 26.0B, the pose her respawn frames end on (compose_respawn.py)
        ("anim", 0x32, [0], 1),
        ("anim", 0x26, [0x0B], 1),
        ("anim", 0x32, [0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6], 16),
        # 23: Diddy's upright launch pose, shown by the tire / bumper bounce (04:4B53 sets $23 for Diddy,
        # $21 for DK); Dixie code switches to the jump animation the next frame (vertical.asm DixieBounce),
        # so this is her jump's first frame
        ("anim", 0x26, [2], 1),
        # 24: jumping or falling with a barrel (00:298B, 00:21B5): held until she lands or throws -> barrel in her
        # hair, as DKL2's carry jump (state $1C, anim $40); barrel position in carry.asm ("carry air")
        ("anim", 0x40, [0], 1),
        # 25-2E: NOT free: the select-game screen reads entry $25 at its ROM address (05:67BC)
        ("keep", 10),
        # 2F-33: helicopter spin (vertical.asm, ST_AIR_LIST_HELI); the list is moved to fit them
        ("anim", 0x25, [0, 2, 3, 4, 5], 5),
    ],
    # cartwheel 00-0D -> ponytail twirl (DKL2 shows 2A frames 1,2,4..F, 3 game frames each)
    # + 0E-12: helicopter frames the twirl shows while airborne (DKL2 script 02:521D), list moved
    0x27: [("anim", 0x2A, [1, 2, 4, 5, 6, 7, 8, 9, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F], 14),
           ("anim", 0x25, [0, 2, 3, 4, 5], 5)],
    # down: crouch 00-05, stand up 06-0A; 0B-1C: low arms-forward pose, not reached in play (the barrel
    # carry is state $24): crouch frame held, no barrel frames
    0x26: [
        ("anim", 0x2C, [0, 0, 1, 1, 2, 2], 6),
        ("anim", 0x2C, [2, 1, 1, 0, 0], 5),
        ("anim", 0x2C, [2], 18),
    ],
    # hit by an enemy: knocked down 00-06, dizzy 07-0D, runs off 0E-11
    0x25: [
        ("anim", 0x33, [0, 1, 2, 3, 4, 5, 6], 7),
        ("anim", 0x33, [7, 8, 9, 0x0A, 0x0B, 0x0C, 0x0B], 7),
        ("anim", 0x23, [0, 2, 4, 6], 4),
    ],
    # tag swap: shrink 00-08 (state $1E)
    0x1E: [("scale", 0x24, 0, [100, 85, 70, 55, 40, 25, 0, 0, 0])],
    # tag swap $21: shrink 00-0B, grow back 0C-13 (stars of Diddy's frames are not kept)
    0x21: [("scale", 0x24, 0, [100, 85, 70, 55, 40, 25, 0, 0, 0, 0, 10, 20,
                               30, 45, 60, 75, 90, 100, 100, 100])],
    # partner comes in after the other Kong was hit (DK hit, recorded with save state dkl1_enemy + Select): tornado
    # 00-05 (no face, kept), pops out 06-11
    0x20: [
        ("keep", 6),
        # 06-11 (11 never shown): she pops out spinning on the spot, as Diddy does: frames built from her twirl
        # (2A), front head (27.2) and Diddy's arms-spread poses (tools/dixie/compose_pop.py -> art/pop_*.txt)
        ("art", ["pop_06", "pop_07", "pop_08", "pop_09", "pop_0a", "pop_0b", "pop_0c", "pop_0d", "pop_0e", "pop_0f",
                 "pop_10", "pop_11"]),
    ],
    # still to verify in-game: $1A,
    # DK barrel ($1F)
    # $16/$17: riding an animal buddy ($17 = Rambi, recorded in level id 1, save state dkl1_ride_rambi; $16 shares
    # the list). Diddy's entries: 00-04 ride cycle / idle bob, 05 jump take-off, 06-07 rising, 08-09 hanging flat
    # above the animal (09 held until landing), 0A pushing against a wall, 0B-12 not reached on Rambi.
    # DKL2 anim 78 = Dixie's version of Diddy's DKL2 anim 77 (seated, legs astride). Each frame's body (colours
    # 1-2, not the hair) is centred on Diddy (x -4), and her lowest pixel is on Diddy's lowest pixel (his metasprites
    # end 5-6 px below his pixels: y -6 seated, 06 -6, 07 -5, 08/09 -13). 08/09: 78.9 rotated 90 degrees clockwise (lies flat, head forward), as Diddy hangs there.
    # Review page: artifacts/dixie_ride/.
    0x16: [("frames", [(0x78, 3, 15, -3, 0), (0x78, 4, 16, -1, 0), (0x78, 5, 17, 2, 0), (0x78, 4, 16, -1, 0),
                       (0x78, 3, 15, -3, 0),
                       (0x78, 6, 17, 6, 0), (0x78, 7, 14, 15, 0), (0x78, 9, 7, 21, 0),
                       (0x78, 9, 1, -29, 90), (0x78, 9, 1, -29, 90),
                       (0x78, 4, 16, -1, 0),
                       (0x78, 5, 17, 2, 0), (0x78, 6, 17, 6, 0), (0x78, 8, 11, 18, 0), (0x78, 8, 11, 18, 0),
                       (0x78, 8, 11, 18, 0), (0x78, 8, 11, 18, 0), (0x78, 7, 14, 15, 0), (0x78, 7, 14, 15, 0)])],
    # $18: crawling on all fours, entered by itself under a low ceiling (level id 18, save state dkl1_crouch from
    # dist/savestates/crouch.sn1): 00 drop, 01-0B loop (6-7 game frames each). Dixie has no crawl in DKL2: Diddy's
    # arms and legs, her slim torso, her 2C.1 head and ponytail (tools/dixie/compose_crawl.py -> art/crawl_*.txt).
    # Review page: artifacts/dixie_crawl/.
    0x18: [("art", [f"crawl_{e:02x}" for e in range(12)])],
    # ropes/poles ($19 pole, $23 rope, shared list): 00-09 climb (Dixie code drives 00-05 = anim 28
    # frames 0,1,3,4,5,7), 0A-39 swinging rope (rope phase picks the entry), 3A-41 grab/turn (anim 29), 42-48 hop to the next rope of a net
    # (DKL2 climb frames hold the chain along their front edge, not centred. Offset measured
    # against DKL2 in game (rope 3-7 px in from her left edge, as the chain in DKL2): 4 for every frame.
    # The rope-fitting page mirrored the rope, so its value (12) put the rope on the wrong side.)
    0x19: [("anim", 0x28, [0, 1, 3, 4, 5, 7, 0, 1, 3, 4], 10,
            {"dx": {0: 4, 1: 4, 3: 4, 4: 4, 5: 4, 7: 4}}),
           # 0A-39: swinging rope (level id 9, x ~1216): entry = $0A + rope phase (0-47), each of Diddy's frames
           # drawn at its place on the swing arc. DKL2 has no swinging rope: Diddy's frames turned into Dixie
           # (tools/dixie/compose_swing.py -> tools/dixie/art/swing_*.txt; one per entry: her ponytail trails her motion)
           ("art", [
               "swing_0a", "swing_0b", "swing_0c", "swing_0d", "swing_0e", "swing_0f", "swing_10", "swing_11",
               "swing_12", "swing_13", "swing_14", "swing_15", "swing_16", "swing_17", "swing_18", "swing_19",
               "swing_1a", "swing_1b", "swing_1c", "swing_1d", "swing_1e", "swing_1f", "swing_20", "swing_21",
               "swing_22", "swing_23", "swing_24", "swing_25", "swing_26", "swing_27", "swing_28", "swing_29",
               "swing_2a", "swing_2b", "swing_2c", "swing_2d", "swing_2e", "swing_2f", "swing_30", "swing_31",
               "swing_32", "swing_33", "swing_34", "swing_35", "swing_36", "swing_37", "swing_38", "swing_39",
           ]),
           ("anim", 0x29, [0, 0, 2, 2, 2, 2, 0, 0], 8, {"dx": {0: 4, 2: 4}}),
           # 42-48: hop to the next rope of a net (tall mast level, level id 11: ropes 32 px apart; holding the
           # d-pad away from the rope's side, DKL1 03:49D1). DKL2 has no such move: Diddy's frames with his head
           # and tail removed and Dixie's DKL2 head pasted on (tools/dixie/compose_net.py -> tools/dixie/art/)
           ("art", ["net_42", "net_43", "net_44", "net_45", "net_46", "net_47", "net_48"])],
    # $1A: walks with arms forward (forced: loops 00-0B, 3 game frames each): Dixie's walk (adaptation)
    0x1A: [("anim", 0x22, [0, 1, 2, 3, 4, 5, 6, 7], 12)],
    # $1F: checkpoint respawn (level start with $C464 set, 0C:5C33; handler 03:45CA, 3 game frames per entry,
    # then state $29). 00 empty, 01-04 spinning ring flattening into a disc (shared with DK, kept); 05-0E Diddy
    # falls out of the disc tail first. Dixie: the disc + her falling pose 26.0B coming out feet first
    # (tools/dixie/compose_respawn.py -> art/respawn_*.txt, up to 10 objects: build_gfx.ART_MAX_OBJS)
    0x1F: [("keep", 5), ("art", [f"respawn_{e:02x}" for e in range(0x05, 0x0F)])],
    # swimming: Dixie code sets the frame (water.asm), entries 0-7 = anim 2D, 8-10 unused
    0x22: [("anim", 0x2D, [0, 1, 2, 3, 4, 5, 6, 7, 7, 7, 7], 11)],
    # $24: carry the DK barrel (recorded in level 1: run into it with B held): pick up 00-05, carry walk
    # 06-0F (loops, freezes when standing), throw 10-1E (B released) -> DKL2 pick up 3F, carry walk 40,
    # throw 41 (DKL2 scripts 02:576F / 02:58F4 play 3F 0-6 and 41 0-B in order)
    0x24: [("anim", 0x3F, [0, 1, 2, 3, 4, 5, 6], 6),
           ("anim", 0x40, [0, 1, 2, 3, 4, 5, 6, 7], 10),
           # throw: DKL1 lets go of the barrel after entry $18, DKL2 flings it on 41.8 -> one frame per
           # entry for 41.0-8 (10-18), follow-through 9-B after the release (19-1E)
           ("anim", 0x41, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 0x0A, 0x0A, 0x0B, 0x0B], 15)],
}

# lists shared by two states: map one of them only
ALIASES = {0x17: 0x16, 0x23: 0x19, 0x1B: 0x29}

# ROM regions kept free for Dixie code (bank, start, end): never used for graphics
CODE_REGIONS = [(0x1C, 0x45E0, 0x6560)]   # $4020-$45DF given back to graphics; $45E0+ holds hook pads (map.asm $45EB)
