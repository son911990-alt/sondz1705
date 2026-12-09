"""Enforce presenter-controlled slide advancement in exported presentations."""
from __future__ import annotations
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn


def enforce_click_to_advance(prs):
    """Set every slide to manual advancement and remove timed advance attributes."""
    report=[]
    for index, slide in enumerate(prs.slides, 1):
        transition = next((node for node in slide._element if node.tag == qn('p:transition')), None)
        if transition is not None:
            transition.set('advClick', '1')
            transition.attrib.pop('advTm', None)
        # Also enforce the policy in Morph AlternateContent Choice/Fallback branches.
        for node in slide._element.iter():
            if node.tag == qn('p:transition'):
                node.set('advClick', '1')
                node.attrib.pop('advTm', None)
        report.append({'slide_number': index, 'advance': 'click_only', 'timed_advance': False})
    return {'policy': 'click_to_advance_only', 'slides': report,
            'autoplay_media': 'none_embedded_by_builder', 'runtime_verified': False}


def inspect_interaction_policy(pptx_path):
    """Inspect package XML for timed slide advance and autoplay media declarations."""
    from zipfile import ZipFile
    from lxml import etree
    issues=[]; slide_rows=[]; media=[]
    with ZipFile(pptx_path) as zf:
        for name in sorted(n for n in zf.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')):
            root=etree.fromstring(zf.read(name))
            transitions=root.xpath('.//*[local-name()="transition"]')
            timed=[t.get('advTm') for t in transitions if t.get('advTm') is not None]
            if timed: issues.append({'part':name,'code':'TIMED_SLIDE_ADVANCE','values':timed})
            for t in transitions:
                if t.get('advClick') not in (None,'1'):
                    issues.append({'part':name,'code':'CLICK_ADVANCE_DISABLED'})
            slide_rows.append({'part':name,'transition_count':len(transitions),'timed_advance':bool(timed),
                               'click_advance':all(t.get('advClick') in (None,'1') for t in transitions)})
        media=[n for n in zf.namelist() if n.startswith('ppt/media/')]
        # Any media payload is reported; this builder does not author audio/video autoplay.
        for name in zf.namelist():
            if name.startswith('ppt/slides/slide') and name.endswith('.xml'):
                root=etree.fromstring(zf.read(name))
                if root.xpath('.//*[local-name()="audio"] | .//*[local-name()="video"] | .//*[local-name()="audioFile"] | .//*[local-name()="videoFile"]'):
                    issues.append({'part':name,'code':'MEDIA_AUTOPLAY_OR_MEDIA_OBJECT_PRESENT'})
    return {'valid':not issues,'issues':issues,'slides':slide_rows,'media_parts':media,
            'scope':'Package XML policy inspection only; does not verify Microsoft PowerPoint runtime interaction.'}
