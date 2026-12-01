// Single source of the baseline map geometry (game/oracle.py SOLID_TILES).
// Included inside module scope by player_core and game_scene.
function solid(input signed [7:0] cx, input signed [7:0] cy);
    begin
        solid = ((cy >= 13) && !(cx >= 18 && cx <= 21))
             || (cy == 9  && cx >= 9  && cx <= 13)
             || (cy == 8  && cx >= 27 && cx <= 31)
             || (cy == 11 && cx >= 35 && cx <= 37);
    end
endfunction
