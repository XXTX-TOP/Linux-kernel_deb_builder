'use strict';
'require view';
'require rpc';

var board = rpc.declare({ object: 'system', method: 'board', expect: { '': {} } });
return view.extend({
    load: function() { return board(); },
    render: function(info) {
        return E('div', {}, [
            E('h2', {}, _('XXTX Firmware')),
            E('p', {}, [String(info.model || info.board_name), ' · ', String((info.release || {}).target || '')]),
            E('p', {}, _('Check signed releases for this target. Run xxtx-upgrade prepare TAG on the router to verify the image, check compatibility and back up the configuration.')),
            E('a', { href: 'https://xxtx-top.github.io/Linux-kernel_deb_builder/#/openwrt',
                     target: '_blank', rel: 'noopener noreferrer' }, _('Firmware and test results'))
        ]);
    },
    handleSaveApply: null, handleSave: null, handleReset: null
});
