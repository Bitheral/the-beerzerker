"""
    Author:  Nathan Dow / Bitheral
    Created: 23/10/2020
"""
import asyncio
import pygame
import consts
import os
import util
import datetime
import pytmx

from gui import MainMenu, SplashScreen, DebugOverlay, GameOverlay, CreditScreen, PauseOverlay, SettingScreen, \
    GameOverOverlay, DisturbingSoundScreen
from enums import Screens


# Draws the tiled menu background, scaled to the window
def render_menu_background():
    background = pytmx.load_pygame(consts.MANIFEST["TEXTURES"]["GUI"]["background"], pixelalpha=True)
    size = pygame.display.get_surface().get_size()

    bg = pygame.Surface(size)
    for layer in background.visible_layers:
        if isinstance(layer, pytmx.TiledTileLayer):
            for x, y, gid in layer:
                tile = background.get_tile_image_by_gid(gid)
                if tile:
                    bg.blit(tile, (x * background.tilewidth, y * background.tileheight))
    return bg.convert()


async def main():
    # Setup pygame
    consts.clock = pygame.time.Clock()
    pygame.init()
    pygame.mixer.init()
    pygame.font.init()
    consts.LOGGER.info("Pygame", "Pygame and its components have been initialized")

    # Loads the settings, or creates them if there are none
    util.load_settings_file()

    if os.path.exists("manifest.json"):
        consts.LOGGER.info("Valhalla", "Settings file already exists; ")
        util.load_manifest_file()

    util.load_high_score()

    # Checks if fullscreen setting is true
    if util.IS_WEB:
        window = pygame.display.set_mode(util.get_web_window_size())
    elif consts.SETTINGS['FULLSCREEN']:
        # Makes window fullscreen to screen resolution if so. (0, 0) uses the desktop resolution
        window = pygame.display.set_mode(util.get_monitor_size() or (0, 0), pygame.FULLSCREEN)
    else:

        # Makes window to specified screen resolution in settings file
        window = pygame.display.set_mode(
            (consts.SETTINGS['RESOLUTION']['WIDTH'], consts.SETTINGS['RESOLUTION']['HEIGHT']))

    # Creates window
    pygame.display.set_caption("The BeerZerker")
    pygame.display.set_icon(util.Image(consts.MANIFEST["TEXTURES"]["SPRITES"]["beer_bottle"]).render())
    consts.LOGGER.info("Pygame", "Created window")

    start_time = pygame.time.get_ticks()

    #
    # Initialize all GUIScreens
    splash_screen = SplashScreen()
    main_menu = MainMenu()
    settings_screen = SettingScreen()
    credit_screen = CreditScreen()
    debug_overlay = DebugOverlay()
    sound_warning_screen = DisturbingSoundScreen()
    menu_background = render_menu_background()

    while consts.running:
        # Reset the screen everyframe so that we
        # don't have a transparent background each frame refresh
        window.fill((0, 0, 0))

        # Probably unneccessary to have a Mouse constant, just use pygame.mouse
        consts.MOUSE.update(pygame.mouse.get_pos())
        consts.LOGGER.launch_time = datetime.datetime.now()

        if consts.current_screen != Screens.GAME:
            window.blit(menu_background, (0, 0))

        # Stores the current screen in a temporary value
        # to report to logger when the screen has changed
        temp_screen = consts.current_screen

        # Render splashscreen
        #
        if consts.current_screen == Screens.SPLASHSCREEN:
            if not splash_screen.loaded():
                splash_screen.render()
                splash_screen.handle_key_event()
            else:
                consts.current_screen = Screens.MAIN_MENU

        # Render Main menu
        #
        elif consts.current_screen == Screens.MAIN_MENU:
            main_menu.render()
            main_menu.handle_mouse_event()
            main_menu.handle_key_event()

        # Render Settings screen
        #
        elif consts.current_screen == Screens.SETTINGS:
            settings_screen.render()
            settings_screen.handle_mouse_event()
            settings_screen.handle_key_event()

        # Render Credits screen
        #
        elif consts.current_screen == Screens.CREDITS:
            credit_screen.render()
            credit_screen.handle_mouse_event()
            credit_screen.handle_key_event()

        # Render game screen
        #
        elif consts.current_screen == Screens.GAME:

            # Initialize game overlays

            # Check if game has ended
            if consts.game.is_game_over():
                game_result = GameOverOverlay()

                consts.game.render()
                game_result.handle_mouse_event()
                game_result.render()
            else:

                # Render game whilst the game hasn't ended
                consts.game.render()

                if consts.SETTINGS['DEBUG_OVERLAY']:
                    debug_overlay.render()
                else:
                    GameOverlay().render()

                if not consts.game.paused:
                    consts.game.update()
                else:
                    game_pause = PauseOverlay()
                    game_pause.handle_mouse_event()
                    game_pause.render()

        # Quit game if player screen reaches Screens.QUIT
        #
        elif consts.current_screen == Screens.QUIT:
            if util.IS_WEB:
                # A browser tab can't be quit, go back to the menu instead
                consts.current_screen = Screens.MAIN_MENU
            elif not pygame.mixer.get_busy():
                consts.LOGGER.info("VALHALLA", "QUIT Screen recognised. Quitting game...")
                pygame.quit()
                util.quit_game()
            else:
                if consts.game is not None:
                    if consts.game.music.get_busy():
                        consts.game.music.stop()
                        consts.LOGGER.info("VALHALLA", "QUIT Screen recognised. Quitting game...")
                        pygame.quit()
                        util.quit_game()


        elif consts.current_screen == Screens.SOUND_WARNING:
            sound_warning_screen.render()
            sound_warning_screen.handle_mouse_event()

        # Show debug overlay
        if consts.SETTINGS['DEBUG_OVERLAY']:
            debug_overlay.render()

            # Log updated screen
            if temp_screen != consts.current_screen:
                consts.LOGGER.info("Valhalla",
                                   f"Switched screens from {Screens(temp_screen).name} to {Screens(consts.current_screen).name}")

        for event in pygame.event.get():

            if event.type == pygame.KEYDOWN:
                # Toggle debug overlay if F12 key is pressed
                if event.key == pygame.K_F12:
                    if consts.SETTINGS['DEBUG_OVERLAY']:
                        consts.LOGGER.debug("Valhalla", "Hiding debug overlay")
                    else:
                        consts.LOGGER.debug("Valhalla", "Showing debug overlay")
                    consts.SETTINGS['DEBUG_OVERLAY'] = not consts.SETTINGS['DEBUG_OVERLAY']

                if consts.game is not None:
                    # Pause/unpause the game if escape button is pressed
                    if event.key == pygame.K_ESCAPE:
                        consts.game.pause(not consts.game.paused)

            if event.type == pygame.KEYUP:
                consts.LOGGER.info("VALHALLA", f"{pygame.key.name(event.key).capitalize()} key pressed")

            # If window "x" button pressed, close the game
            if event.type == pygame.QUIT:
                consts.current_screen = Screens.QUIT

        pygame.display.update()

        # Movement and timers are counted in frames, so this also sets the game speed
        consts.clock.tick(60)

        # Hands control back to the browser, which would freeze otherwise
        await asyncio.sleep(0)


async def run_game():
    try:
        await main()
    except util.ValhallaException as e:
        consts.LOGGER.write_message("")
        consts.LOGGER.write_message("=======================================================================")
        consts.LOGGER.write_message("To report this bug, please give this log to the developers")
        consts.LOGGER.write_message("")
        traces = []
        tb = e.__traceback__
        while tb is not None:
            traces.append({
                "filename": tb.tb_frame.f_code.co_filename,
                "name": tb.tb_frame.f_code.co_name,
                "lineno": tb.tb_lineno
            })
            tb = tb.tb_next

        for trace in traces:
            file_dir = trace['filename'].split('/')
            traceStr = f"File {file_dir[len(file_dir) - 1]}:{trace['lineno']} in {trace['name']}"
            consts.LOGGER.error("VALHALLA", traceStr)
        consts.LOGGER.error("VALHALLA", e)
        consts.LOGGER.stop()


asyncio.run(run_game())
