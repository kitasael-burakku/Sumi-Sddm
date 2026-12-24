# Generado por tools/sumi-sddm gen desde argparse y el esquema. No editar a mano.

function __sumi_sddm_at --argument-names target mode
    set -e argv[1..2]
    set -l words (commandline --current-process --tokens-raw --cut-at-cursor)
    set -e words[1]
    set -l context
    set -l used
    set -l pending
    set -l stop
    set -l positional_seen
    set -l interrupted

    for word in $words
        if set -q pending[1]
            if string match -qr -- '^-[^0-9]' "$word"
                return 1
            end
            set -e pending[1]
        else if not set -q stop[1]; and test "$word" = --
            set stop yes
        else if not set -q stop[1]; and string match -qr -- '^-[^0-9]' "$word"
            set -l option (string split -m 1 -- '=' "$word")[1]
            set -l valued
            switch "$context/$option"
                case '/-h' '/--help'
                    true
                case 'version/-h' 'version/--help' 'version/--json'
                    true
                case 'config/-h' 'config/--help'
                    true
                case 'config/path/-h' 'config/path/--help' 'config/path/--json'
                    true
                case 'config/schema/-h' 'config/schema/--help' 'config/schema/--json'
                    true
                case 'config/show/-h' 'config/show/--help' 'config/show/--json'
                    true
                case 'config/fonts/-h' 'config/fonts/--help' 'config/fonts/--json'
                    true
                case 'config/get/-h' 'config/get/--help' 'config/get/--json'
                    true
                case 'config/set/-h' 'config/set/--help' 'config/set/--json'
                    true
                case 'config/set/--expect'
                    set valued yes
                case 'config/unset/-h' 'config/unset/--help' 'config/unset/--json'
                    true
                case 'config/unset/--expect'
                    set valued yes
                case 'config/edit/-h' 'config/edit/--help'
                    true
                case 'config/validate/-h' 'config/validate/--help' 'config/validate/--json'
                    true
                case 'config/reset/-h' 'config/reset/--help' 'config/reset/--json'
                    true
                case 'config/reset/--expect'
                    set valued yes
                case 'config/restore/-h' 'config/restore/--help' 'config/restore/--json'
                    true
                case 'config/restore/--expect'
                    set valued yes
                case 'wallpaper/-h' 'wallpaper/--help'
                    true
                case 'wallpaper/set/-h' 'wallpaper/set/--help' 'wallpaper/set/--json'
                    true
                case 'wallpaper/set/--expect'
                    set valued yes
                case 'wallpaper/clear/-h' 'wallpaper/clear/--help' 'wallpaper/clear/--json'
                    true
                case 'wallpaper/clear/--expect'
                    set valued yes
                case 'wallpaper/info/-h' 'wallpaper/info/--help' 'wallpaper/info/--json'
                    true
                case 'avatar/-h' 'avatar/--help'
                    true
                case 'avatar/set/-h' 'avatar/set/--help' 'avatar/set/--json'
                    true
                case 'avatar/info/-h' 'avatar/info/--help' 'avatar/info/--json'
                    true
                case 'avatar/clear/-h' 'avatar/clear/--help' 'avatar/clear/--json'
                    true
                case 'system/-h' 'system/--help'
                    true
                case 'system/status/-h' 'system/status/--help' 'system/status/--json'
                    true
                case 'system/probe/-h' 'system/probe/--help' 'system/probe/--json'
                    true
                case 'system/apply/-h' 'system/apply/--help' 'system/apply/--json'
                    true
                case 'system/reset/-h' 'system/reset/--help' 'system/reset/--json'
                    true
                case 'system/rollback/-h' 'system/rollback/--help' 'system/rollback/--json'
                    true
                case 'system/activate/-h' 'system/activate/--help' 'system/activate/--json'
                    true
                case 'system/log/-h' 'system/log/--help' 'system/log/--json'
                    true
                case 'system/log/--boot'
                    set valued yes
                case 'system/deactivate/-h' 'system/deactivate/--help' 'system/deactivate/--json'
                    true
                case 'install/-h' 'install/--help' 'install/--user' 'install/--status' 'install/--json'
                    true
                case 'uninstall/-h' 'uninstall/--help' 'uninstall/--user' 'uninstall/--json'
                    true
                case 'preview/-h' 'preview/--help' 'preview/--json'
                    true
                case 'preview/--out' 'preview/--scenario' 'preview/--size' 'preview/--backend'
                    set valued yes
                case 'try/-h' 'try/--help' 'try/--yes'
                    true
                case '*'
                    return 1
            end
            set -a used "$option"
            set -q positional_seen[1]; and set interrupted yes
            if set -q valued[1]
                test "$option" = "$word"; and set pending "$option"
            else if test "$option" != "$word"
                return 1
            end
        else
            set -l next
            switch "$context/$word"
                    case '/version'
                        set next 'version'
                    case '/config'
                        set next 'config'
                    case '/wallpaper'
                        set next 'wallpaper'
                    case '/avatar'
                        set next 'avatar'
                    case '/system'
                        set next 'system'
                    case '/install'
                        set next 'install'
                    case '/uninstall'
                        set next 'uninstall'
                    case '/preview'
                        set next 'preview'
                    case '/try'
                        set next 'try'
                    case 'config/path'
                        set next 'config/path'
                    case 'config/schema'
                        set next 'config/schema'
                    case 'config/show'
                        set next 'config/show'
                    case 'config/fonts'
                        set next 'config/fonts'
                    case 'config/get'
                        set next 'config/get'
                    case 'config/set'
                        set next 'config/set'
                    case 'config/unset'
                        set next 'config/unset'
                    case 'config/edit'
                        set next 'config/edit'
                    case 'config/validate'
                        set next 'config/validate'
                    case 'config/reset'
                        set next 'config/reset'
                    case 'config/restore'
                        set next 'config/restore'
                    case 'wallpaper/set'
                        set next 'wallpaper/set'
                    case 'wallpaper/clear'
                        set next 'wallpaper/clear'
                    case 'wallpaper/info'
                        set next 'wallpaper/info'
                    case 'avatar/set'
                        set next 'avatar/set'
                    case 'avatar/info'
                        set next 'avatar/info'
                    case 'avatar/clear'
                        set next 'avatar/clear'
                    case 'system/status'
                        set next 'system/status'
                    case 'system/probe'
                        set next 'system/probe'
                    case 'system/apply'
                        set next 'system/apply'
                    case 'system/reset'
                        set next 'system/reset'
                    case 'system/rollback'
                        set next 'system/rollback'
                    case 'system/activate'
                        set next 'system/activate'
                    case 'system/log'
                        set next 'system/log'
                    case 'system/deactivate'
                        set next 'system/deactivate'
            end
            if set -q next[1]
                set context "$next"
                set -e used stop
            else
                switch "$context"
                    case '' 'config' 'wallpaper' 'avatar' 'system'
                        return 1
                end
                set positional_seen yes
            end
        end
    end

    test "$context" = "$target"; or return 1
    switch "$mode"
        case option option-repeat
            not set -q stop[1]; or return 1
            # A value completion must stay active immediately after its own option.
            if set -q pending[1]
                contains -- "$pending" $argv
                return
            end
            test "$mode" = option-repeat; and return 0
            for option in $argv
                contains -- "$option" $used; and return 1
            end
        case first first-path first-path-literal
            not set -q pending[1]; and not set -q positional_seen[1]; or return 1
            switch "$mode"
                case first-path
                    not set -q stop[1]; or return 1
                case first-path-literal
                    set -q stop[1]; or return 1
            end
        case repeat
            not set -q pending[1]; and not set -q interrupted[1]; or return 1
    end
    return 0
end

function __sumi_sddm_pairs
    if string match -q -- '*=*' (commandline -ct)
        printf '%s\n' 'backgroundFill=crop' 'backgroundFill=fit' 'backgroundFill=stretch' 'notchStartExpanded=true' 'notchStartExpanded=false' 'waves=true' 'waves=false' 'waveReact=true' 'waveReact=false' 'clockPosition=center' 'clockPosition=top-left' 'clockPosition=top-right' 'clockPosition=bottom-left' 'clockPosition=bottom-right' 'clockFormat=24h' 'clockFormat=12h' 'clockSeconds=true' 'clockSeconds=false' 'clockWeight=thin' 'clockWeight=light' 'clockWeight=regular' 'clockWeight=medium' 'userStrip=always' 'userStrip=auto' 'userStrip=never' 'userNames=true' 'userNames=false' 'manualUser=auto' 'manualUser=always' 'manualUser=never' 'showShutdown=true' 'showShutdown=false' 'showRestart=true' 'showRestart=false' 'showSuspend=true' 'showSuspend=false' 'animations=true' 'animations=false' 'multiMonitor=all' 'multiMonitor=primary'
    else
        printf '%s\n' 'background=' 'backgroundFill=' 'blurRadius=' 'dimOpacity=' 'backgroundColor=' 'accentColor=' 'textColor=' 'errorColor=' 'notchColor=' 'fieldColor=' 'fontFamily=' 'uiScale=' 'fontScale=' 'notchCompactWidth=' 'notchCompactHeight=' 'notchExpandedWidth=' 'notchRadius=' 'notchShoulder=' 'notchStartExpanded=' 'notchIdleCollapse=' 'waves=' 'waveSize=' 'waveSpeed=' 'waveOpacity=' 'waveColor=' 'waveReact=' 'clockPosition=' 'clockFormat=' 'clockSeconds=' 'clockScale=' 'clockWeight=' 'clockOffsetX=' 'clockOffsetY=' 'dateFormat=' 'userStrip=' 'avatarSize=' 'userNames=' 'userInactiveOpacity=' 'userStripMargin=' 'manualUser=' 'showShutdown=' 'showRestart=' 'showSuspend=' 'animations=' 'animationSpeed=' 'multiMonitor=' 'authTimeout='
    end
end

function __sumi_sddm_path
    set -l token (commandline -ct | string collect)
    if string match -q -- '--*=*' "$token"
        # Only complete the value, including when it starts with a quote.
        set -l value (string replace -r -- '^--[^=]*=' '' "$token" | string collect)
        __fish_complete_path "$value"
    else
        # A bare path beginning with '-' could be parsed as an option.
        __fish_complete_path "$token" | string replace -r -- '^-(?=[^0-9])' './-'
    end
end

complete -c sumi-sddm -f
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'version\'' '-d' 'muestra la versión y el tipo de instalación'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'config\'' '-d' 'consulta y edita los ajustes de usuario'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'wallpaper\'' '-d' 'gestiona el fondo de la pantalla de inicio'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'avatar\'' '-d' 'tu avatar en la pantalla de inicio (AccountsService)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'system\'' '-d' 'tema instalado en el sistema (helper con pkexec)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'install\'' '-d' 'instala una copia de usuario o consulta su estado'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'uninstall\'' '-d' 'retira la copia de usuario'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'preview\'' '-d' 'crea una captura de la vista previa'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'command\'' '-a' '\'try\'' '-d' 'abre una ventana de prueba del greeter'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'version\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'version\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'path\'' '-d' 'ruta de la configuración'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'schema\'' '-d' 'esquema de ajustes'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'show\'' '-d' 'ajustes efectivos'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'fonts\'' '-d' 'fuentes instaladas'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'get\'' '-d' 'consulta el valor de un ajuste'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'set\'' '-d' 'guarda valores de configuración'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'unset\'' '-d' 'recupera los valores por defecto de las claves indicadas'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'edit\'' '-d' 'abre $EDITOR con todas las claves; valida antes de guardar (sin --json)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'validate\'' '-d' 'valida un archivo de configuración'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'reset\'' '-d' 'vuelve a los valores por defecto'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'command\'' '-a' '\'restore\'' '-d' 'recupera la copia anterior'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/path\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/path\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/schema\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/schema\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/show\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/show\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/fonts\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/fonts\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/get\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/get\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/get\' \'first\'' '-a' '\'background\' \'backgroundFill\' \'blurRadius\' \'dimOpacity\' \'backgroundColor\' \'accentColor\' \'textColor\' \'errorColor\' \'notchColor\' \'fieldColor\' \'fontFamily\' \'uiScale\' \'fontScale\' \'notchCompactWidth\' \'notchCompactHeight\' \'notchExpandedWidth\' \'notchRadius\' \'notchShoulder\' \'notchStartExpanded\' \'notchIdleCollapse\' \'waves\' \'waveSize\' \'waveSpeed\' \'waveOpacity\' \'waveColor\' \'waveReact\' \'clockPosition\' \'clockFormat\' \'clockSeconds\' \'clockScale\' \'clockWeight\' \'clockOffsetX\' \'clockOffsetY\' \'dateFormat\' \'userStrip\' \'avatarSize\' \'userNames\' \'userInactiveOpacity\' \'userStripMargin\' \'manualUser\' \'showShutdown\' \'showRestart\' \'showSuspend\' \'animations\' \'animationSpeed\' \'multiMonitor\' \'authTimeout\''
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/set\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/set\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/set\' \'option\' \'--expect\'' '-l' 'expect' '-x' '-d' 'escribe sólo si la configuración sigue con esta huella (la «stamp» de config show)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/set\' \'repeat\'' '-a' '(__sumi_sddm_pairs)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/unset\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/unset\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/unset\' \'option\' \'--expect\'' '-l' 'expect' '-x' '-d' 'escribe sólo si la configuración sigue con esta huella (la «stamp» de config show)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/unset\' \'repeat\'' '-a' '\'background\' \'backgroundFill\' \'blurRadius\' \'dimOpacity\' \'backgroundColor\' \'accentColor\' \'textColor\' \'errorColor\' \'notchColor\' \'fieldColor\' \'fontFamily\' \'uiScale\' \'fontScale\' \'notchCompactWidth\' \'notchCompactHeight\' \'notchExpandedWidth\' \'notchRadius\' \'notchShoulder\' \'notchStartExpanded\' \'notchIdleCollapse\' \'waves\' \'waveSize\' \'waveSpeed\' \'waveOpacity\' \'waveColor\' \'waveReact\' \'clockPosition\' \'clockFormat\' \'clockSeconds\' \'clockScale\' \'clockWeight\' \'clockOffsetX\' \'clockOffsetY\' \'dateFormat\' \'userStrip\' \'avatarSize\' \'userNames\' \'userInactiveOpacity\' \'userStripMargin\' \'manualUser\' \'showShutdown\' \'showRestart\' \'showSuspend\' \'animations\' \'animationSpeed\' \'multiMonitor\' \'authTimeout\''
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/edit\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/validate\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/validate\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/validate\' \'first-path\'' '-a' '(__sumi_sddm_path)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/validate\' \'first-path-literal\'' '-F'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/reset\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/reset\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/reset\' \'option\' \'--expect\'' '-l' 'expect' '-x' '-d' 'escribe sólo si la configuración sigue con esta huella (la «stamp» de config show)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/restore\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/restore\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'config/restore\' \'option\' \'--expect\'' '-l' 'expect' '-x' '-d' 'escribe sólo si la configuración sigue con esta huella (la «stamp» de config show)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper\' \'command\'' '-a' '\'set\'' '-d' 'importa un fondo'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper\' \'command\'' '-a' '\'clear\'' '-d' 'retira el fondo de usuario'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper\' \'command\'' '-a' '\'info\'' '-d' 'consulta el fondo de usuario'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/set\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/set\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/set\' \'option\' \'--expect\'' '-l' 'expect' '-x' '-d' 'escribe sólo si la configuración sigue con esta huella (la «stamp» de config show)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/set\' \'first-path\'' '-a' '(__sumi_sddm_path)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/set\' \'first-path-literal\'' '-F'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/clear\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/clear\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/clear\' \'option\' \'--expect\'' '-l' 'expect' '-x' '-d' 'escribe sólo si la configuración sigue con esta huella (la «stamp» de config show)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/info\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'wallpaper/info\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar\' \'command\'' '-a' '\'set\'' '-d' 'recorta y guarda una imagen de avatar'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar\' \'command\'' '-a' '\'info\'' '-d' 'consulta el avatar'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar\' \'command\'' '-a' '\'clear\'' '-d' 'retira el avatar'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/set\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/set\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/set\' \'first-path\'' '-a' '(__sumi_sddm_path)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/set\' \'first-path-literal\'' '-F'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/info\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/info\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/clear\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'avatar/clear\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'status\'' '-d' 'consulta el estado de SDDM y del tema'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'probe\'' '-d' 'prueba la configuración'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'apply\'' '-d' 'aplica los ajustes al tema instalado'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'reset\'' '-d' 'retira los ajustes aplicados'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'rollback\'' '-d' 'recupera los ajustes aplicados anteriormente'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'activate\'' '-d' 'activa el tema Sumi'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'log\'' '-d' 'qué pasó en la pantalla de inicio (journal, sin root)'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'command\'' '-a' '\'deactivate\'' '-d' 'vuelve a otro tema de SDDM'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/status\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/status\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/probe\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/probe\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/apply\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/apply\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/reset\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/reset\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/rollback\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/rollback\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/activate\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/activate\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/log\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/log\' \'option\' \'--boot\'' '-l' 'boot' '-x' '-d' '0 = este arranque, -1 = el anterior…'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/log\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/deactivate\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'system/deactivate\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'install\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'install\' \'option\' \'--user\' \'--status\'' '-l' 'user' '-d' 'copia a ~/.local/share/sumi-sddm y lanzador en ~/.local/bin'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'install\' \'option\' \'--status\' \'--user\'' '-l' 'status' '-d' 'consulta el estado de la instalación de usuario'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'install\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'uninstall\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'uninstall\' \'option\' \'--user\'' '-l' 'user' '-d' 'retira la instalación de usuario'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'uninstall\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'preview\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'preview\' \'option\' \'--out\'' '-l' 'out' '-x' '-a' '(__sumi_sddm_path)' '-d' 'ruta del PNG de salida'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'preview\' \'option\' \'--scenario\'' '-l' 'scenario' '-x' '-a' '\'compact\' \'expanded\' \'typing\' \'caps\' \'authenticating\' \'failed\' \'info\' \'sessions\' \'confirm\' \'manual\' \'other\' \'nopass\' \'single\' \'many\' \'nosessions\' \'secondary\'' '-d' 'escenario de la vista previa'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'preview\' \'option\' \'--size\'' '-l' 'size' '-x' '-d' 'resolución AnchoxAlto'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'preview\' \'option\' \'--backend\'' '-l' 'backend' '-x' '-a' '\'auto\' \'software\' \'opengl\'' '-d' 'auto: OpenGL y, si no hay contexto gráfico, software'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'preview\' \'option\' \'--json\'' '-l' 'json' '-d' 'respuesta JSON'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'try\' \'option\' \'-h\' \'--help\'' '-s' 'h' '-l' 'help' '-d' 'show this help message and exit'
complete -c sumi-sddm '-n' '__sumi_sddm_at \'try\' \'option\' \'--yes\'' '-l' 'yes' '-d' 'confirma la apertura de la ventana'
